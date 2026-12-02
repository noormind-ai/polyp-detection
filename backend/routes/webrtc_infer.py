"""Experimental, optional WebRTC transport for live inference.

Signaling (one offer, one answer) plus receiving a continuous video track,
re-encoding each frame to JPEG and handing it to the exact same
infer_frame() the JPEG-over-WebSocket path already calls — see
backend/routes/infer.py's _stream_frames. Nothing about the model or its
engines changes; only how a frame arrives at this process.

This is a brand-new route, never touched by /ws/infer or /ws/infer-file.
aiortc is imported lazily, only inside the handler below — a deployment
that never installs it (see requirements-webrtc.txt) is completely
unaffected by this file existing, the same pattern
backend/services/engine.py already uses for making the `modal` package
optional.
"""
import asyncio
import collections
import json
import logging
import time

from fastapi import APIRouter, WebSocket

from backend import auth
from backend.services import engine, spectate_bus, turn_credentials
from backend.services.auto_capture import AutoCapture, CaptureSettings, sharpness
from backend.services.auto_record import AutoRecord, Settings
from backend.services.in_body import EVAL_INTERVAL_S, InBodyGate

# The address THIS PROCESS uses to reach the TURN relay (coturn, same box).
# Deliberately the box's PRIVATE address, not its public one -- confirmed by
# direct testing 2026-11-18: a process can't reliably reach its own public
# IP from inside the same machine (a routing quirk called hairpin NAT; many
# providers' networks don't support it), even though that exact IP is fully
# reachable from the outside. A direct aioice.turn.create_turn_endpoint()
# call against the public IP timed out with zero log entries on coturn's
# side; the identical call against the private IP succeeded immediately.
# The BROWSER's TURN address is unaffected by this -- it's genuinely
# external, so it keeps using the public host (derived from the page's own
# URL in frontend/src/lib/webrtcTransport.ts, not this constant).
import os
TURN_HOST_INTERNAL = os.environ.get("TURN_HOST_INTERNAL", "192.168.158.12")

log = logging.getLogger("webrtc_infer")

router = APIRouter()

# How often the inference loop logs, so a real session doesn't spam one line
# per frame but still shows up quickly in the log.
FRAME_LOG_EVERY = 30

# Close code when the video pipe has failed for good: tells the browser
# "rebuild", as distinct from 1011 ("this server can't do WebRTC at all",
# which makes the browser fall back to JPEG instead of retrying).
WS_CLOSE_PIPE_FAILED = 4000

# Inferred frames kept, newest last, so the browser can ask "file frame #N"
# and get the exact picture its boxes were computed on -- the browser never
# has that frame itself in this mode. At the ~10 fps the CPU engine infers,
# 150 is ~15 s, comfortably more than auto-capture's 1 s best-frame window
# plus a slow round trip. ~230 KB each at 320px: ~35 MB per live session.
RING_FRAMES = 150
# ...but bounded by memory too, because the browser streams the source's
# native size by default (720x576 PAL: ~1.2 MB each raw). Past this budget
# fewer frames are kept: ~5 s at 720x576, still well over the 1 s best-frame
# window. A 1080p source (~6 MB each) keeps only ~1 s -- pick a fixed width
# in the UI for a source that large.
RING_BYTES = 64 * 1024 * 1024
# Model input side when the engine doesn't say (the Modal engine).
DEFAULT_MODEL_SIDE = 640
# In-body verdict pushed to the browser at most this often while nothing
# changes (it is a readout; a change is always sent at once).
INBODY_REPORT_EVERY_S = 0.4
# A recording the server failed to open (full disk, bad case id) is not
# retried on every gate evaluation -- once per this long instead.
AUTO_START_RETRY_S = 30.0
# Frames with boxes waiting for the auto-capture worker. It needs ~1 ms per
# frame (sharpness on a 160px copy), so this only fills if something is badly
# wrong; past it frames are dropped rather than held in memory (~1.2 MB each
# at 720x576).
CAPTURE_QUEUE_MAX = 30
# JPEG quality for the copy sent to spectators -- same as the browser's own
# frames in JPEG mode, which is what the spectator view was built around.
SPECTATE_JPEG_QUALITY = 85
# Longest side of the spectator copy. The model's own input (320-640) looked
# too small to a reviewer; the full received frame (1344x1080 live) costs
# ~2x the bytes of this for little visible gain on a laptop-sized view.
SPECTATE_MAX_SIDE = 960
# How long a recording cut off by a dropped connection is held open for the
# browser to reconnect and continue it. Closing it at once split one
# procedure into several files, one per drop (seen 2026-12-02: one case in
# 4 pieces). Must stay under recordings.STALE_AFTER_S, or a held recording is
# listed as "interrupted" while it waits.
RECONNECT_GRACE_S = 90.0

# Keeps references to in-flight spectator sends so asyncio can't garbage
# collect them mid-flight (same reason as infer.py's _spectate_tasks).
_spectate_tasks: set[asyncio.Task] = set()


def _model_side(eng) -> int:
    """The square side the model resizes every frame to (320 or 640 for the
    local RT-DETR variants -- local_cpu.MODELS[name][4])."""
    try:
        from backend.services import local_cpu
        return int(local_cpu.MODELS[eng.name][4])
    except Exception:
        return DEFAULT_MODEL_SIDE


def _fit_for_model(img, side: int):
    """Shrink a frame larger than the model's input BEFORE inference, with
    area averaging. The model's own resize (local_cpu._letterbox/_stretch)
    uses bilinear, which is right for small changes but skips detail and
    aliases on a 3x shrink (960 -> 320). The browser's own canvas shrink --
    what JPEG mode and 320px WebRTC send -- is a smooth one, and the model's
    thresholds were set on frames like that. Returns (image, factor to scale
    boxes back to the original frame)."""
    h, w = img.shape[:2]
    if max(h, w) <= side:
        return img, 1.0
    import cv2
    r = side / max(h, w)
    small = cv2.resize(img, (max(1, round(w * r)), max(1, round(h * r))),
                       interpolation=cv2.INTER_AREA)
    return small, w / small.shape[1]


def _scale_boxes(detections: list, k: float) -> list:
    out = []
    for d in detections:
        b = d.get("bbox")
        if isinstance(b, (list, tuple)) and len(b) == 4:
            d = {**d, "bbox": [round(float(v) * k, 1) for v in b]}
        out.append(d)
    return out


class _Session:
    """State shared between the frame loop and the control-message loop of
    one WebRTC connection. Single event loop, so no locking beyond `send`."""

    def __init__(self, websocket: WebSocket, user: str, case_id: str | None = None):
        self.websocket = websocket
        self.user = user
        # From ?case_id= at connect time: the key spectators watch this
        # session under. None = nobody can spectate it (older client).
        self.case_id = case_id
        # One spectator send in flight at most; a frame that arrives while
        # one is still going is simply not mirrored (see _spectate_feed).
        self.spectate_busy = False
        self.recording = None  # webrtc_recorder.ServerRecording while one is open
        # (recording, future) while a start is still running in its worker
        # thread -- see _handle_record and the cleanup in webrtc_infer_stream.
        self.starting: tuple | None = None
        self.frame_no = 0
        # frame number -> (bgr image, recording id or None, offset in it)
        self.ring: "collections.OrderedDict[int, tuple]" = collections.OrderedDict()
        self._send_lock = asyncio.Lock()
        # Auto-record, decided here (see backend/services/auto_record.py).
        # Inert until the browser sends its settings ({"type": "auto"}).
        self.gate = InBodyGate()
        self.auto = AutoRecord()
        self.size: tuple | None = None  # what the browser says it sends
        self.last_gate_at = 0.0
        self.retry_start_at = 0.0
        self.inbody_sent: tuple | None = None
        self.inbody_sent_at = 0.0
        # The gate's latest verdict (not "confirmed"): a frame filed for
        # review must be inside, same rule the browser applied.
        self.inside = True
        # Auto-capture, decided here (see backend/services/auto_capture.py).
        # Off until the browser sends {"type": "capture_settings"} -- a page
        # from before this change never does, and keeps filing its own way.
        self.capture = AutoCapture()
        self.capture_on = False
        self.capture_q: asyncio.Queue | None = None
        self.capture_worker: asyncio.Task | None = None
        self.capture_tasks: set = set()

    def rec_state(self) -> str:
        r = self.recording
        if r is None or r.stopped:
            return "none"
        return "paused" if r.paused else "recording"

    async def send(self, payload: dict) -> None:
        # Two tasks write to this socket now (results, control replies);
        # one writer at a time keeps their frames from interleaving.
        async with self._send_lock:
            await self.websocket.send_text(json.dumps(payload))

    def rec_mark(self):
        r = self.recording
        if r is None or r.paused or r.stopped:
            return None, None
        return r.id, r.offset_ms

    def remember(self, img) -> int:
        self.frame_no += 1
        rec_id, offset = self.rec_mark()
        self.ring[self.frame_no] = (img, rec_id, offset)
        keep = max(10, min(RING_FRAMES, RING_BYTES // max(1, img.nbytes)))
        while len(self.ring) > keep:
            self.ring.popitem(last=False)
        return self.frame_no


def aiortc_available() -> bool:
    """Honest, lazy answer — same shape as engine.modal_available(). A box
    that never installed aiortc must not be affected by this route existing;
    this is the only place that finds out either way."""
    try:
        import aiortc  # noqa: F401
        return True
    except ImportError:
        return False


async def _consume_track(track, sess: "_Session", eng) -> None:
    """Infer, one frame at a time, always the LATEST one.

    When the engine supports it (local_cpu's _Bound.infer_array — see
    backend/services/local_cpu.py), the decoded pixel array goes straight to
    the model: no JPEG re-encode, no second decode, no lossy round trip for
    data that was never leaving this process anyway. The Modal engine has no
    such method — its infer_frame() genuinely needs bytes to cross an RPC
    boundary to a remote GPU container, so for that engine only, frames are
    re-encoded to JPEG first (the seam this function originally used for
    every engine).

    track.recv() is push-based: frames keep arriving over RTP regardless of
    whether the previous infer_frame() call has returned. A naive
    `while True: frame = await track.recv(); infer(frame)` would let frames
    queue up behind a slow inference call, reintroducing the staleness the
    JPEG path's MAX_IN_FLIGHT=1 (documents/adr/0007) exists to prevent — just
    unboundedly instead of capped at one. This reproduces that same "one
    frame of staleness, never more" behavior on the backend instead: a
    receiver coroutine drains track.recv() as fast as frames arrive and
    always overwrites a single slot; the loop below only ever infers
    whatever is in that slot right now, dropping anything that arrived and
    was overwritten while inference was running.
    """
    user = sess.user
    slot: dict = {"frame": None}
    frame_ready = asyncio.Event()
    model_side = _model_side(eng)

    async def receiver() -> None:
        while True:
            try:
                frame = await track.recv()
            except Exception:
                break
            slot["frame"] = frame
            frame_ready.set()
            # EVERY frame goes to the recording, not just the ones that get
            # inferred -- the recording should be the video, not a slideshow.
            if sess.recording is not None:
                sess.recording.push(frame)

    recv_task = asyncio.create_task(receiver())
    n = 0
    try:
        while True:
            await frame_ready.wait()
            frame_ready.clear()
            frame = slot["frame"]
            if frame is None:
                continue

            # Scope confirmed outside the body: no model run, and no decode
            # either except the few frames the gate itself needs to notice
            # the scope going back in.
            now = time.monotonic()
            gate_due = now - sess.last_gate_at >= EVAL_INTERVAL_S
            if sess.auto.confirmed_out(now) and not gate_due:
                _capture_feed(sess, [], None, None, now)
                continue

            img = frame.to_ndarray(format="bgr24")
            if gate_due:
                sess.last_gate_at = now
                # Never let the gate take inference down with it: any error
                # escaping here would end this whole loop.
                try:
                    await _gate_step(sess, img, now)
                except Exception:
                    log.exception("in-body gate step failed (user=%s)", sess.user)
                if sess.auto.confirmed_out(now):
                    _capture_feed(sess, [], None, None, now)
                    continue
            # The ring keeps the FULL received frame: captures get whatever
            # size the operator chose to stream, not the model's.
            frame_id = sess.remember(img)
            small, back = _fit_for_model(img, model_side)

            try:
                if hasattr(eng, "infer_array"):
                    detections, timing = await eng.infer_array(small)
                else:
                    import cv2
                    ok, buf = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 85])
                    if not ok:
                        continue
                    detections, timing = await eng.infer_frame(buf.tobytes())
            except Exception as e:
                log.error("webrtc frame inference error (user=%s): %s", user, e)
                await sess.send({"error": str(e)[:200]})
                continue
            if back != 1.0:
                detections = _scale_boxes(detections, back)

            n += 1
            # `frame` is this result's number, for "file frame #N" below;
            # `rec` is where this frame sits in the open recording, so a
            # browser-side capture (dr-found) can link to that moment.
            # `w`/`h` is the size the boxes are in -- the frame as RECEIVED,
            # which WebRTC may have shrunk below what the browser sent on a
            # congested link; the browser rescales to its own canvas.
            out = {"boxes": detections, "timing": timing, "frame": frame_id,
                   "w": int(img.shape[1]), "h": int(img.shape[0])}
            rec_id, offset = sess.ring[frame_id][1:]
            if rec_id:
                out["rec"] = {"id": rec_id, "offset_ms": offset}
            await sess.send(out)
            # Only AFTER the boxes are on their way, and only a queue put:
            # auto-capture never adds to the live overlay's latency.
            _capture_feed(sess, detections, img, frame_id, now)
            # Same rule for spectators: after the boxes, never awaited here.
            _spectate_feed(sess, img, detections, timing)
            if n % FRAME_LOG_EVERY == 0:
                log.info("webrtc frame %d inferred (user=%s)", n, user)
    except Exception:
        pass
    finally:
        recv_task.cancel()
        log.info("webrtc inference loop ended after %d frames (user=%s)", n, user)


def _spectate_feed(sess: "_Session", img, boxes: list, timing: dict) -> None:
    """Mirror one inferred frame to spectators of this case, the way
    infer.py's _stream_frames does for JPEG mode. Spectators never see the
    WebRTC video itself, so the picture is re-encoded here: the received
    frame (`img`) shrunk to SPECTATE_MAX_SIDE, with `boxes` (in `img`'s
    pixels) scaled to match -- the spectator draws them on the picture as
    sent.

    Costs one dict lookup when nobody is watching. Otherwise starts a task
    and returns: the JPEG encode runs on a worker thread, and a frame is
    skipped while the previous send is still going, so a slow spectator can
    never back up or slow the live loop."""
    case_id = sess.case_id
    if not case_id or sess.spectate_busy or not spectate_bus.has_subscribers(case_id):
        return
    h, w = img.shape[:2]
    k = min(1.0, SPECTATE_MAX_SIDE / max(h, w))
    payload = {
        "boxes": _scale_boxes(boxes, k) if k != 1.0 else boxes,
        "timing": timing,
        "sent_at_ms": int(time.time() * 1000),
        "room_stats": spectate_bus.get_room_stats(case_id),
    }
    sess.spectate_busy = True
    task = asyncio.create_task(_spectate_send(sess, case_id, img, k, payload))
    _spectate_tasks.add(task)
    task.add_done_callback(_spectate_tasks.discard)


def _encode_spectate_jpeg(img, k: float = 1.0) -> bytes | None:
    import cv2
    if k != 1.0:
        h, w = img.shape[:2]
        img = cv2.resize(img, (max(1, round(w * k)), max(1, round(h * k))),
                         interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, SPECTATE_JPEG_QUALITY])
    return buf.tobytes() if ok else None


async def _spectate_send(sess: "_Session", case_id: str, img, k: float, payload: dict) -> None:
    try:
        jpeg = await asyncio.to_thread(_encode_spectate_jpeg, img, k)
        if jpeg:
            await spectate_bus.broadcast(case_id, payload, jpeg)
    except Exception:
        log.warning("spectate send failed for case %s", case_id, exc_info=True)
    finally:
        sess.spectate_busy = False


@router.websocket("/ws/webrtc-infer")
async def webrtc_infer_stream(websocket: WebSocket):
    """Signaling (one offer, one answer — non-trickle ICE for v1) followed
    by receiving a video track and inferring it. Same sign-in gate as
    /ws/infer, same 1008 handshake so the client can tell "sign in" from
    "unreachable". Engine choice comes from ?backend=, read once at connect
    time — same contract as _stream_inference in infer.py."""
    user = auth.read_session(websocket.cookies.get(auth.COOKIE_NAME, ""))
    if not user:
        await websocket.accept()
        await websocket.close(code=1008, reason="sign-in required")
        log.info("WS rejected (webrtc): not signed in")
        return

    await websocket.accept()

    if not aiortc_available():
        await websocket.send_text(json.dumps({
            "error": "WebRTC mode not available on this server (aiortc not installed)",
        }))
        await websocket.close(code=1011)
        return

    try:
        engine_name, eng = engine.resolve(websocket.query_params.get("backend"))
    except ValueError as e:
        await websocket.send_text(json.dumps({"error": str(e)}))
        await websocket.close()
        return

    from aiortc import RTCConfiguration, RTCIceServer, RTCPeerConnection, RTCSessionDescription

    # Short-lived credentials for the self-hosted TURN relay (coturn on this
    # same box, port 3478 -- opened by the hosting provider 2026-11-17,
    # confirmed reachable with a real STUN/TURN packet, not just a raw
    # connect). Generated fresh per connection; sent to the browser as the
    # FIRST message, before any offer/answer, because the browser's
    # RTCPeerConnection needs its full iceServers list (including this) at
    # construction time -- before it starts gathering candidates, not after.
    # Always exactly one setup message before anything else, so the client
    # never has to guess whether one is coming -- a deployment with no TURN
    # configured still sends a plain "ready" so the client isn't left
    # waiting forever for a message that was never going to arrive.
    turn = turn_credentials.generate()
    if turn:
        await websocket.send_text(json.dumps({"type": "turn", **turn}))
    else:
        await websocket.send_text(json.dumps({"type": "ready"}))

    ice_servers = [RTCIceServer(urls="stun:stun.l.google.com:19302")]
    if turn:
        # aiortc only ever uses the first turn: URL it finds for a given
        # RTCIceServer (confirmed by reading aiortc's own source,
        # rtcicetransport.py's connection_kwargs) -- one plain UDP URL is
        # enough here. TURN_HOST_INTERNAL, not a public address: this
        # connection is this same box talking to its own TURN relay.
        ice_servers.append(RTCIceServer(
            urls=f"turn:{TURN_HOST_INTERNAL}:3478",
            username=turn["username"], credential=turn["password"],
        ))
    # Without any ICE server this box only ever offers its own private
    # address as a candidate (it sits behind its hosting provider's private
    # network -- confirmed 2026-11-07), which the browser has no way to
    # reach. STUN alone reports a public address but can't open a door the
    # provider's firewall has closed for everything except a few fixed
    # ports -- that's what the TURN entry above is actually for.
    pc = RTCPeerConnection(RTCConfiguration(iceServers=ice_servers))
    track_task: asyncio.Task | None = None
    # The browser already sends its case id (LiveCameraPlayer.tsx). A bad
    # one just means no spectating -- never a reason to refuse the session.
    case_id = websocket.query_params.get("case_id") or None
    if case_id:
        try:
            from backend.routes.feedback import _check_id
            _check_id(case_id, "case_id")
        except Exception:
            case_id = None
    sess = _Session(websocket, user, case_id)
    # Lists this session in the spectator lobby (spectators only -- see
    # spectate_bus.mark_room_active's `transport`).
    room = (spectate_bus.mark_room_active(case_id, engine_name, user, transport="webrtc")
            if case_id else None)

    @pc.on("track")
    def on_track(track):
        nonlocal track_task
        if track.kind == "video":
            log.info("webrtc video track received (user=%s, engine=%s)", user, engine_name)
            track_task = asyncio.create_task(_consume_track(track, sess, eng))

    @pc.on("connectionstatechange")
    async def on_state_change():
        log.info("webrtc connection state: %s (user=%s)", pc.connectionState, user)
        # "failed" never heals (and aiortc can't ICE-restart). Close the
        # socket so the browser rebuilds at once instead of waiting for its
        # own timers, and so the finally-block below finalizes the recording
        # now rather than holding it open on a dead pipe. See
        # documents/design/webrtc-connection-recovery.md.
        if pc.connectionState == "failed":
            try:
                await websocket.close(code=WS_CLOSE_PIPE_FAILED)
            except Exception:
                pass  # already closing

    try:
        # The first message that matters is the offer. Anything else before
        # it (a record/capture command from a client that sent too early) is
        # skipped, not fatal: rejecting it used to drop the whole connection,
        # which is what made WebRTC mode fail to connect most of the time
        # once auto-record could fire before the offer went out.
        while True:
            msg = json.loads(await websocket.receive_text())
            if msg.get("type") == "offer":
                break
            log.warning("webrtc: ignoring %r received before the offer (user=%s)",
                        msg.get("type"), user)

        await pc.setRemoteDescription(RTCSessionDescription(sdp=msg["sdp"], type="offer"))
        answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)
        await sess.send({"type": "answer", "sdp": pc.localDescription.sdp})
        log.info("webrtc signaling complete (user=%s, engine=%s)", user, engine_name)

        # From here on the client only sends control messages (record /
        # capture); results are pushed from _consume_track above. The
        # socket's own close/disconnect is what ends the session.
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            await _handle_control(sess, msg)
    except Exception as e:
        log.info("webrtc session ended (user=%s): %s", user, e)
    finally:
        if room is not None:
            spectate_bus.mark_room_inactive_if_mine(case_id, room)
        if track_task:
            track_task.cancel()
        if sess.capture_worker is not None:
            sess.capture_worker.cancel()
        # A dropped connection must not leave a recording open forever: close
        # it now. Its metadata says why, so the next incident is readable.
        if sess.starting is not None:
            # A start was cut off by the disconnect: let it finish, then close it.
            starting, fut = sess.starting
            sess.starting = None
            try:
                await fut
                if sess.recording is None:
                    sess.recording = starting
            except Exception:
                pass  # it failed to start: nothing to close
        if sess.recording is not None and not sess.recording.stopped:
            rec, sess.recording = sess.recording, None
            _park(sess.user, rec)
        await pc.close()


async def _handle_control(sess: _Session, msg: dict) -> None:
    """Commands from the browser.

    Auto-record's in-body rules are decided HERE ("auto" only carries the
    browser's switches; see _gate_step), and so is auto-capture
    ("capture_settings" carries its switches; see _capture_feed). Manual
    record commands still come from the browser. "capture" (file frame #N)
    stays for pages loaded before server-side capture existed."""
    kind = msg.get("type")
    if kind == "auto":
        _handle_auto(sess, msg)
    elif kind == "record":
        await _handle_record(sess, msg)
    elif kind == "capture":
        await _handle_capture(sess, msg)
    elif kind == "capture_settings":
        await _handle_capture_settings(sess, msg)


def _handle_auto(sess: _Session, msg: dict) -> None:
    s = Settings.from_msg(msg)
    if s.filter and not sess.auto.settings.filter:
        sess.gate.reset()  # re-enabled mid-session: no stale verdict
    sess.auto.configure(s)
    w, h = msg.get("w"), msg.get("h")
    if w and h:
        sess.size = (w, h)


async def _gate_step(sess: _Session, img, now: float) -> None:
    """One in-body evaluation: update the verdict, apply auto-record, and
    tell the browser (its in-body panel, box overlay and AI-health banner)."""
    inside = sess.gate.update(img) if sess.auto.settings.filter else True
    sess.inside = inside
    sess.auto.note(inside, now)
    if sess.starting is None:
        action = sess.auto.step(sess.rec_state(), now)
        if action:
            await _apply_auto(sess, action, now)

    confirmed = sess.auto.confirmed_out(now)
    state = (inside, confirmed)
    if state != sess.inbody_sent or now - sess.inbody_sent_at >= INBODY_REPORT_EVERY_S:
        sess.inbody_sent, sess.inbody_sent_at = state, now
        f = sess.gate.features if sess.auto.settings.filter else None
        await sess.send({"type": "inbody", "inside": inside, "confirmed_out": confirmed,
                         "p": round(sess.gate.p, 4), "motion": sess.gate.motion,
                         "f": f.as_dict() if f else None})


async def _apply_auto(sess: _Session, action: str, now: float) -> None:
    rec = sess.recording
    s = sess.auto.settings
    if action == "pause" and rec is not None:
        rec.pause()
        log.info("server recording %s auto-paused: out of body (user=%s)", rec.id, sess.user)
        await _send_rec_state(sess, rec)
    elif action == "start":
        if rec is not None and not rec.stopped:
            rec.resume()
            await _send_rec_state(sess, rec)
        elif now >= sess.retry_start_at:
            if not await _rec_start(sess, s.case_id, s.source, sess.size):
                sess.retry_start_at = now + AUTO_START_RETRY_S
    elif action == "stop" and rec is not None:
        # The procedure is over. Stopping flushes and remuxes the file, which
        # takes a while -- so not on the frame loop.
        sess.recording = None
        asyncio.create_task(_rec_stop(sess, rec, "out-of-body", case_end=True))


async def _send_rec_state(sess: _Session, rec) -> None:
    await sess.send({"type": "recording", "state": "paused" if rec.paused else "recording",
                     "recording_id": rec.id, "case_id": rec.case_id})


# (user, case id) -> (recording, task that closes it when the wait runs out).
# Recordings whose connection dropped, waiting for the browser to come back.
_parked: dict = {}


def _park(user: str, rec) -> None:
    """Hold a recording whose connection dropped, instead of closing it. A
    reconnect for the same case continues it (_unpark); otherwise it closes
    as "disconnect" after RECONNECT_GRACE_S, the same as before this existed.
    The outage itself is not in the file -- nothing arrived -- so the video
    jumps straight from before the drop to after it."""
    rec.pause()
    key = (user, rec.case_id)
    old = _parked.pop(key, None)
    if old is not None:  # cannot normally happen; never leave one open
        old[1].cancel()
        asyncio.create_task(asyncio.to_thread(old[0].stop, "disconnect"))

    async def expire():
        await asyncio.sleep(RECONNECT_GRACE_S)
        if _parked.get(key, (None,))[0] is rec:
            del _parked[key]
            await asyncio.to_thread(rec.stop, "disconnect")

    _parked[key] = (rec, asyncio.create_task(expire()))
    log.info("server recording %s held %.0fs for a reconnect (user=%s)",
             rec.id, RECONNECT_GRACE_S, user)


def _unpark(user: str, case_id: str):
    """The held recording for this user and case, taken back, or None."""
    entry = _parked.pop((user, case_id), None)
    if entry is None:
        return None
    rec, task = entry
    task.cancel()
    if rec.stopped:
        return None
    return rec


async def _rec_start(sess: _Session, case_id: str, source: str, size) -> bool:
    from fastapi import HTTPException
    from backend.services.webrtc_recorder import ServerRecording

    held = _unpark(sess.user, case_id)
    if held is not None:
        held.resume()
        sess.recording = held
        log.info("server recording %s continued after a reconnect (user=%s)", held.id, sess.user)
        await _send_rec_state(sess, held)
        return True

    rec = ServerRecording(case_id, sess.user, source, size=size)
    # Track the start while it runs. If the connection drops now, this
    # handler is cancelled mid-await, but the thread still creates the
    # recording; the connection's cleanup must find it and stop it, or
    # it stays "recording" forever with 0 s of video (seen in the
    # 2026-11-24 reconnect e2e run). shield: the start itself is never
    # abandoned half-done.
    fut = asyncio.ensure_future(asyncio.to_thread(rec.start))
    sess.starting = (rec, fut)
    try:
        await asyncio.shield(fut)
    except HTTPException as e:
        sess.starting = None
        await sess.send({"type": "recording", "state": "error", "error": str(e.detail)})
        return False
    except Exception as e:
        sess.starting = None
        log.exception("server recording failed to start (user=%s)", sess.user)
        await sess.send({"type": "recording", "state": "error", "error": str(e)[:200]})
        return False
    sess.starting = None
    sess.recording = rec
    log.info("server recording %s started (user=%s, case=%s)", rec.id, sess.user, rec.case_id)
    await _send_rec_state(sess, rec)
    return True


async def _rec_stop(sess: _Session, rec, reason: str, case_end: bool = False) -> None:
    await asyncio.to_thread(rec.stop, reason)
    # case_end: an out-of-body stop -- this patient is over, so the browser
    # rotates its case id (kiosk) and the next recording files under a new one.
    await sess.send({"type": "recording", "state": "complete", "recording_id": rec.id,
                     "case_id": rec.case_id, "duration_ms": rec.offset_ms,
                     "reason": reason, "case_end": case_end})


async def _handle_record(sess: _Session, msg: dict) -> None:
    """Manual record commands (the "Save video" switch, session stop)."""
    action = msg.get("action")
    rec = sess.recording
    if action == "start":
        if rec is None or rec.stopped:
            source = msg.get("source") if msg.get("source") in ("camera", "screen") else "camera"
            await _rec_start(sess, str(msg.get("case_id", "")), source, (msg.get("w"), msg.get("h")))
            return
        rec.resume()
    elif rec is None or rec.stopped:
        await sess.send({"type": "recording", "state": "idle"})
        return
    elif action == "pause":
        rec.pause()
    elif action == "resume":
        rec.resume()
    elif action == "stop":
        sess.recording = None
        await _rec_stop(sess, rec, str(msg.get("reason") or "manual")[:32])
        return
    else:
        return
    await _send_rec_state(sess, rec)


async def _handle_capture(sess: _Session, msg: dict) -> None:
    """File one inferred frame as an auto-capture, exactly as POST
    /feedback/{case}/auto-capture would -- same table, same fields -- but
    with the picture taken from the ring instead of uploaded. Only pages from
    before server-side capture send this (see _handle_capture_settings)."""
    ref = msg.get("ref")
    frame_id = msg.get("frame")
    entry = sess.ring.get(frame_id) if isinstance(frame_id, int) else None
    if entry is None:
        await sess.send({"type": "captured", "ref": ref, "error": "frame no longer held"})
        return
    img, rec_id, offset = entry
    case_id = str(msg.get("case_id", ""))
    capture_kind = msg.get("kind") if msg.get("kind") in ("first", "best") else ""
    try:
        filename = await asyncio.to_thread(
            _encode_and_save, case_id, img, msg.get("boxes") or [], (rec_id, offset), capture_kind)
    except Exception as e:
        log.warning("webrtc capture failed (user=%s): %s", sess.user, e)
        await sess.send({"type": "captured", "ref": ref, "error": str(e)[:200]})
        return
    await sess.send({"type": "captured", "ref": ref, "filename": filename, "case_id": case_id,
                     "width": int(img.shape[1]), "height": int(img.shape[0])})


def _encode_and_save(case_id: str, img, boxes: list, meta, kind: str) -> str:
    """Blocking: JPEG encode + disk write + database row. Worker thread only --
    the encode alone is ~3 ms at 720x576 and ~12 ms at 1080p, time the event
    loop would otherwise spend not sending boxes."""
    import cv2
    from backend.routes import feedback
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise ValueError("jpeg encode failed")
    rec_id, offset = meta if meta else (None, None)
    return feedback._save_and_record(case_id, buf.tobytes(), None, {
        "source": "auto", "status": "pending",
        "ai_detections": json.dumps(boxes),
        "recording_id": rec_id or "",
        "video_offset_ms": "" if offset is None else str(offset),
        "capture_kind": kind})


async def _handle_capture_settings(sess: _Session, msg: dict) -> None:
    """The browser's capture switches. The first one also switches the server
    from "file what the browser asks for" to "decide here"."""
    sess.capture.configure(CaptureSettings.from_msg(msg))
    if not sess.capture_on:
        sess.capture_on = True
        sess.capture_q = asyncio.Queue(maxsize=CAPTURE_QUEUE_MAX)
        sess.capture_worker = asyncio.create_task(_capture_worker(sess))
        # The browser keeps filing its own way until it hears this, so a new
        # page talking to a server from before this change loses nothing.
        await sess.send({"type": "capture_mode", "server": True})


def _capture_feed(sess: _Session, detections, img, frame_id, now: float) -> None:
    """One inferred (or skipped) frame, from the frame loop. Cheap on purpose:
    the box filter is a few comparisons; sharpness scoring, the decision and
    the filing all happen in _capture_worker."""
    if not sess.capture_on or not sess.capture.settings.enabled:
        return
    # Same order as the browser: the filters see every inferred frame (the
    # persistence filter counts frames), then outside counts as no detection.
    shown = sess.capture.shown(detections) if detections else []
    if not sess.inside:
        shown = []
    meta = sess.ring[frame_id][1:] if frame_id in sess.ring else (None, None)
    # Tagged with the case it was seen under: a frame still queued when the
    # case id changes belongs to the patient who just left, not the next one.
    case_id = sess.capture.settings.case_id
    try:
        sess.capture_q.put_nowait((case_id, shown, img if shown else None, now, meta))
    except asyncio.QueueFull:
        log.warning("auto-capture queue full, frame dropped (user=%s)", sess.user)


async def _capture_worker(sess: _Session) -> None:
    """Frames in order, one at a time (the rules are a state machine)."""
    while True:
        case_id, shown, img, now, meta = await sess.capture_q.get()
        try:
            sharp = await asyncio.to_thread(sharpness, img) if img is not None else None
            # Checked after the await, so a switch during it is caught too.
            if case_id != sess.capture.settings.case_id:
                continue  # queued under the previous case: see _capture_feed
            for c in sess.capture.step(shown, img, now, meta, sharp=sharp):
                t = asyncio.create_task(_file_auto_capture(sess, c, case_id))
                sess.capture_tasks.add(t)
                t.add_done_callback(sess.capture_tasks.discard)
        except Exception:
            log.exception("auto-capture step failed (user=%s)", sess.user)


async def _file_auto_capture(sess: _Session, c, case_id: str) -> None:
    """File one capture the server decided on, then tell the browser so its
    strip shows it. `auto: true` marks it as the server's own (no ref)."""
    try:
        filename = await asyncio.to_thread(_encode_and_save, case_id, c.img, c.boxes, c.meta, c.kind)
    except Exception as e:
        log.warning("webrtc auto-capture failed (user=%s): %s", sess.user, e)
        return
    try:
        await sess.send({"type": "captured", "auto": True, "kind": c.kind, "boxes": c.boxes,
                         "filename": filename, "case_id": case_id,
                         "width": int(c.img.shape[1]), "height": int(c.img.shape[0])})
    except Exception:
        pass  # filed either way; only the browser's strip tile is missing
