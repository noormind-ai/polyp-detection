"""In-memory pub/sub so a live inference session can be watched by a second,
read-only browser (spectator mode) without touching the primary inference
path at all.

Still deliberately minimal, not a general session registry: infer.py knows
nothing about "sessions" beyond a bare case_id string on the query string.
This module tracks two things and nothing more — who wants to be told about a
case_id's frames (_subscribers), and which case_ids currently have a live room
to watch (_active_rooms, so the spectator lobby page has something to list).
Both are pure in-memory bookkeeping: a server restart clears them, same as
every other case_id-keyed thing in this app (case IDs themselves are never
persisted either — see infer.py's _new_case_id).

Nothing here may ever raise into the caller — broadcast() is invoked
fire-and-forget from the hot per-frame loop in infer.py, and a spectator-side
problem (a slow consumer, a dead socket) must never slow or break the primary
client's response.
"""

import asyncio
import json
import logging
import time

from fastapi import WebSocket

log = logging.getLogger("spectate_bus")
netstat_log = logging.getLogger("netstat")

# One send may not hang around waiting for a stalled spectator connection —
# that would let a single bad viewer back up delivery to everyone else.
SEND_TIMEOUT_S = 2.0

_subscribers: dict[str, set[WebSocket]] = {}
_active_rooms: dict[str, dict] = {}
# The room's own client-side connection stats (received count, round-trip
# average split into server/network, fps) -- a browser-side measurement the
# server has no other way to know, since it only sees its own side of each
# request. The room POSTs these to /api/spectate/{case_id}/room-stats on its
# own throttle (a couple of seconds, not per-frame); this is just the latest
# value, overwritten each time, not a history.
_room_stats: dict[str, dict] = {}
# case_ids an operator has asked to stop, from a DIFFERENT browser/tab/device
# than the one running the session -- see /api/sessions/{case_id}/stop. The
# live loop in infer.py polls this because nothing else can reach into
# another tab's running websocket.
_stop_requested: set[str] = set()


def mark_room_active(case_id: str, engine: str, user: str | None = None,
                     transport: str = "ws") -> dict:
    """Called once when a real live-camera session's websocket opens (see
    infer.py's infer_stream) — this is what makes a session show up in the
    spectator lobby. Never called for file-replay sessions (/ws/infer-file):
    those are one person's own test, not a room for anyone else to watch.

    `user` is who to show when a second operator finds this room already open
    (see /api/sessions/active) -- optional only because older call sites may
    not have a user handy; a room with it unset just shows as unattributed.

    `transport` is "webrtc" for a room registered by webrtc_infer.py. Those
    are listed for spectators only, not in /api/sessions/active: that
    endpoint's "stop" button relies on a polling loop only /ws/infer has."""
    room = {
        "case_id": case_id, "started_at": time.time(), "engine": engine, "user": user,
        "transport": transport,
    }
    _active_rooms[case_id] = room
    return room


def mark_room_inactive(case_id: str) -> None:
    _active_rooms.pop(case_id, None)
    _room_stats.pop(case_id, None)
    _stats_log_at.pop(case_id, None)
    _stop_requested.discard(case_id)


def mark_room_inactive_if_mine(case_id: str, room: dict) -> None:
    """mark_room_inactive, but only if `room` (what mark_room_active
    returned) is still the registered one. A WebRTC session that rebuilds
    its connection opens the new one under the same case_id before the old
    one finishes cleaning up; the old one must not unlist the new one."""
    if _active_rooms.get(case_id) is room:
        mark_room_inactive(case_id)


def request_stop(case_id: str) -> None:
    """Ask a live session running in some OTHER tab/device to end itself.
    The loop in infer.py polls stop_requested() between frames -- that is
    the only way to reach into a websocket this process does not own."""
    _stop_requested.add(case_id)


def stop_requested(case_id: str) -> bool:
    return case_id in _stop_requested


# How often set_room_stats writes a log line for a given case -- the room
# itself already throttles its POSTs to a couple of seconds; this throttles
# again on top so a long session does not spend one log line per POST.
STATS_LOG_INTERVAL_S = 10.0
_stats_log_at: dict[str, float] = {}


def set_room_stats(case_id: str, stats: dict) -> None:
    _room_stats[case_id] = stats
    now = time.time()
    last = _stats_log_at.get(case_id, 0.0)
    if now - last < STATS_LOG_INTERVAL_S:
        return
    _stats_log_at[case_id] = now
    netstat_log.info(
        "case=%s rtt=%dms server=%dms net=%dms fps=%.1f uplink=%.2fMbps sent=%d recv=%d",
        case_id, stats.get("rtt_ms", 0), stats.get("avg_ms", 0), stats.get("net_ms", 0),
        stats.get("fps", 0.0), stats.get("uplink_mbps", 0.0), stats.get("sent", 0), stats.get("received", 0),
    )


def get_room_stats(case_id: str) -> dict | None:
    return _room_stats.get(case_id)


def list_active_rooms() -> list[dict]:
    """Newest first — the room someone just started is the one most likely
    to be the one being asked about."""
    return sorted(_active_rooms.values(), key=lambda r: r["started_at"], reverse=True)


def subscribe(case_id: str, ws: WebSocket) -> None:
    _subscribers.setdefault(case_id, set()).add(ws)


def unsubscribe(case_id: str, ws: WebSocket) -> None:
    subs = _subscribers.get(case_id)
    if not subs:
        return
    subs.discard(ws)
    if not subs:
        _subscribers.pop(case_id, None)


def has_subscribers(case_id: str) -> bool:
    """Checked before doing any work for a broadcast — a procedure with
    nobody watching should cost the main loop one dict lookup, nothing more."""
    return bool(_subscribers.get(case_id))


async def _safe_send(ws: WebSocket, case_id: str, frame: bytes) -> None:
    try:
        await asyncio.wait_for(ws.send_bytes(frame), timeout=SEND_TIMEOUT_S)
    except Exception:
        # Dead or stalled — drop them. They'll notice on their own socket and
        # can reconnect; this function's only job is to never let that block
        # or fail the frame currently being served to the room.
        unsubscribe(case_id, ws)


def pack(payload: dict, jpeg: bytes) -> bytes:
    """One binary message: a 4-byte big-endian length, that many bytes of JSON,
    then the JPEG verbatim.

    The JPEG used to travel base64-encoded inside the JSON, which costs a flat
    33% on much the largest part of every message -- about 11 KB of JPEG became
    close to 15 KB on the wire, every frame, for every spectator.

    Framed into ONE message rather than sending the JSON and the JPEG as two,
    so there is no pairing to get wrong: a spectator cannot receive metadata
    whose picture never arrives, and there is no state to keep between
    messages. WebSocket would preserve the order of two messages, but it would
    not make a half-delivered pair impossible the way a single message does."""
    meta = json.dumps(payload).encode("utf-8")
    return len(meta).to_bytes(4, "big") + meta + jpeg


async def broadcast(case_id: str, payload: dict, jpeg: bytes) -> None:
    """Best-effort fan-out. Never raises — every failure mode ends up as a
    dropped subscriber, not an exception the caller has to handle."""
    subs = _subscribers.get(case_id)
    if not subs:
        return
    try:
        frame = pack(payload, jpeg)
        # Snapshot before iterating: unsubscribe() can mutate the live set
        # concurrently (a spectator disconnecting mid-broadcast).
        targets = list(subs)
        await asyncio.gather(
            *(_safe_send(ws, case_id, frame) for ws in targets),
            return_exceptions=True,
        )
    except Exception:
        log.warning("spectate broadcast failed for case %s", case_id, exc_info=True)
