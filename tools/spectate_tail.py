"""Stopgap spectator view for WebRTC sessions: video only, from the recording
file the live backend is already writing. Runs as its OWN process, so it can
be started without restarting (and interrupting) the live backend.

Why it exists: until backend/routes/webrtc_infer.py mirrors frames to
spectate_bus (commit a6bb1d5), a WebRTC session is invisible to the normal
spectator page. That fix needs a backend restart. This needs none -- it only
reads files from disk. Delete it once the backend fix is live.

What it can and cannot show:
  - Video, about 2-3 s behind live: the recorder writes a fragmented MP4 and
    a fragment only lands on disk at each keyframe (every GOP=60 frames, see
    backend/services/webrtc_recorder.py).
  - No detection boxes: those exist only inside the live backend's memory.
  - Only while the server is recording. Recording pauses when the scope is
    out of the body, and the picture freezes then.

How it reads a file that is still being written: the file is ftyp + moov
(the "init" part, at the very start) then moof+mdat pairs, one per
fragment. Each tick it walks the top-level box headers from where it last
stopped (8-16 bytes read per box, the payload skipped), and for every
complete new fragment decodes init + that fragment from memory. A fragment
always starts on a keyframe, so it decodes on its own.

Access: same sign-in cookie and the same POLYP_SPECTATOR_USERS allowlist as
the normal spectator page (backend/auth.py), so run it with backend/.env.

Run:  uvicorn tools.spectate_tail:app --host 127.0.0.1 --port 19005
(from the repo root, PYTHONPATH must reach the `backend` package.)
"""
from __future__ import annotations

import asyncio
import io
import json
import logging
import os
import re
import time
from pathlib import Path

from fastapi import FastAPI, WebSocket
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi import Request

from backend import auth

log = logging.getLogger("spectate_tail")

REC_DIR = Path(os.environ.get(
    "SPECTATE_TAIL_REC_DIR",
    Path(__file__).resolve().parents[1] / "backend" / "data" / "recordings"))
# A recording file not written for this long is treated as "not live".
LIVE_WITHIN_S = 15.0
POLL_S = 0.5
# Frames sent per second while replaying a fragment, and their max width.
# Small on purpose: this shares the box with the live CPU inference.
SEND_FPS = 8
MAX_WIDTH = 640
JPEG_QUALITY = 75
_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

app = FastAPI()


# ---- reading a growing fragmented MP4 -----------------------------------

def _box_header(f, pos: int, file_size: int):
    """-> (type, total size) of the top-level box at `pos`, or None if its
    header or body is not fully on disk yet."""
    if pos + 8 > file_size:
        return None
    f.seek(pos)
    head = f.read(8)
    size = int.from_bytes(head[:4], "big")
    kind = head[4:8].decode("latin-1")
    if size == 1:
        if pos + 16 > file_size:
            return None
        size = int.from_bytes(f.read(8), "big")
    elif size == 0:
        return None  # "to end of file": still being written
    if size < 8 or pos + size > file_size:
        return None
    return kind, size


class FragmentReader:
    """Yields each complete new fragment of one recording file as
    init-bytes + fragment-bytes, a standalone decodable MP4."""

    def __init__(self, path: Path, start_at_end: bool = True):
        self.path = path
        self.init: bytes | None = None
        self.pos = 0
        self.start_at_end = start_at_end

    def new_fragments(self) -> list[bytes]:
        out: list[bytes] = []
        size = self.path.stat().st_size
        with open(self.path, "rb") as f:
            if self.init is None:
                pos = 0
                while True:
                    h = _box_header(f, pos, size)
                    if h is None:
                        return out  # moov not written yet
                    pos += h[1]
                    if h[0] == "moov":
                        break
                f.seek(0)
                self.init = f.read(pos)
                self.pos = pos
            frag_start = None
            pending: list[tuple[int, int]] = []
            while True:
                h = _box_header(f, self.pos, size)
                if h is None:
                    break
                kind, bsize = h
                if kind == "moof":
                    frag_start = self.pos
                elif kind == "mdat" and frag_start is not None:
                    pending.append((frag_start, self.pos + bsize))
                    frag_start = None
                self.pos += bsize
            if frag_start is not None:
                self.pos = frag_start  # moof without its mdat yet: reread next time
            if self.start_at_end and pending:
                pending = pending[-1:]  # joining late: only the newest one
            self.start_at_end = False
            for a, b in pending:
                f.seek(a)
                out.append(self.init + f.read(b - a))
        return out


def decode_fragment(data: bytes) -> tuple[list[bytes], float]:
    """-> (JPEGs evenly picked to SEND_FPS, fragment duration in seconds)."""
    import av
    import cv2

    frames, times = [], []
    with av.open(io.BytesIO(data), format="mp4") as c:
        s = c.streams.video[0]
        s.thread_count = 1
        for fr in c.decode(s):
            frames.append(fr)
            times.append(float(fr.time or 0.0))
    if not frames:
        return [], 0.0
    dur = max(0.1, (times[-1] - times[0]) + 1 / 30)
    want = max(1, round(dur * SEND_FPS))
    step = max(1, len(frames) // want)
    out = []
    for fr in frames[::step]:
        img = fr.to_ndarray(format="bgr24")
        h, w = img.shape[:2]
        if w > MAX_WIDTH:
            img = cv2.resize(img, (MAX_WIDTH, round(h * MAX_WIDTH / w)), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
        if ok:
            out.append(buf.tobytes())
    return out, dur


def live_file(case_id: str) -> Path | None:
    d = REC_DIR / case_id
    if not d.is_dir():
        return None
    files = sorted(d.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
    if files and time.time() - files[0].stat().st_mtime < LIVE_WITHIN_S:
        return files[0]
    return None


def live_cases() -> list[dict]:
    out = []
    if REC_DIR.is_dir():
        for d in REC_DIR.iterdir():
            if d.is_dir() and _SAFE_ID.match(d.name):
                p = live_file(d.name)
                if p:
                    out.append({"case_id": d.name, "updated": p.stat().st_mtime})
    return sorted(out, key=lambda r: r["updated"], reverse=True)


# ---- web ------------------------------------------------------------------

def _user(cookies) -> str | None:
    u = auth.read_session(cookies.get(auth.COOKIE_NAME, ""))
    return u if u and auth.is_spectator_user(u) else None


@app.get("/rooms")
async def rooms(request: Request):
    if not _user(request.cookies):
        return JSONResponse({"error": "sign in to the polyp app first (same browser), with a spectator account"}, 403)
    return {"rooms": live_cases()}


@app.websocket("/ws/{case_id}")
async def watch(ws: WebSocket, case_id: str):
    await ws.accept()
    user = _user(ws.cookies)
    if not user or not _SAFE_ID.match(case_id):
        await ws.close(code=1008, reason="not authorised to spectate")
        return
    log.info("tail spectate opened | case=%s | user=%s", case_id, user)
    reader: FragmentReader | None = None
    last_status = None

    async def status(s: str):
        nonlocal last_status
        if s != last_status:
            last_status = s
            await ws.send_text(json.dumps({"status": s}))

    async def watch_disconnect():
        try:
            while True:
                await ws.receive_text()
        except Exception:
            pass

    gone = asyncio.create_task(watch_disconnect())
    try:
        while not gone.done():
            path = live_file(case_id)
            if path is None:
                await status("waiting")  # not recording (scope out, or ended)
                await asyncio.sleep(1.0)
                continue
            if reader is None or reader.path != path:
                reader = FragmentReader(path)
            frags = await asyncio.to_thread(reader.new_fragments)
            if not frags:
                await asyncio.sleep(POLL_S)
                continue
            await status("live")
            for frag in frags:
                jpegs, dur = await asyncio.to_thread(decode_fragment, frag)
                # Several fragments queued up = we're behind: show them faster.
                gap = dur / max(1, len(jpegs)) / max(1, len(frags))
                for j in jpegs:
                    if gone.done():
                        break
                    await ws.send_bytes(j)
                    await asyncio.sleep(gap)
    except Exception as e:
        log.info("tail spectate ended | case=%s | %s", case_id, e)
    finally:
        gone.cancel()
        log.info("tail spectate closed | case=%s | user=%s", case_id, user)


PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Live spectator (video only)</title>
<style>
body{margin:0;background:#0b0f14;color:#dbe4ee;font:15px system-ui,sans-serif}
header{padding:10px 14px;background:#121821;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
#note{font-size:13px;color:#f3c969}
main{padding:14px}
a{color:#7cc4ff}
img{max-width:100%;max-height:85vh;display:block;margin:auto;background:#000}
#st{font-weight:600}
li{margin:6px 0}
</style></head><body>
<header><b>Live spectator</b><span id="st"></span>
<span id="note">Video only, about 2-3 s behind. No detection boxes in this view.
Freezes while the scope is out of the body.</span></header>
<main id="m"></main>
<script>
const m = document.getElementById("m"), st = document.getElementById("st");
const caseId = new URLSearchParams(location.search).get("case");
function lobby(){
  fetch("rooms",{credentials:"include"}).then(r=>r.json()).then(d=>{
    if(d.error){m.textContent=d.error;return;}
    if(!d.rooms.length){m.textContent="No case is being recorded right now. Refreshing...";}
    else m.innerHTML="<ul>"+d.rooms.map(r=>`<li><a href="?case=${r.case_id}">Case ${r.case_id}</a></li>`).join("")+"</ul>";
    setTimeout(lobby,3000);
  }).catch(()=>{m.textContent="Server unreachable. Retrying...";setTimeout(lobby,3000);});
}
function watch(){
  m.innerHTML='<p><a href="./">&larr; all cases</a> &nbsp; Case '+caseId+'</p><img id="v">';
  const v=document.getElementById("v");
  let url=null;
  const proto=location.protocol==="https:"?"wss:":"ws:";
  const ws=new WebSocket(proto+"//"+location.host+location.pathname.replace(/[^/]*$/,"")+"ws/"+encodeURIComponent(caseId));
  ws.binaryType="blob";
  ws.onmessage=e=>{
    if(typeof e.data==="string"){const s=JSON.parse(e.data).status;
      st.textContent=s==="live"?"LIVE":"Waiting for recording...";return;}
    const u=URL.createObjectURL(e.data); v.src=u; if(url)URL.revokeObjectURL(url); url=u;
  };
  ws.onclose=e=>{st.textContent=e.code===1008?"Not allowed: sign in to the polyp app first, with a spectator account":"Disconnected, reconnecting...";
    if(e.code!==1008)setTimeout(watch,2000);};
}
caseId?watch():lobby();
</script></body></html>"""


@app.get("/")
async def page():
    return HTMLResponse(PAGE, headers={"Cache-Control": "no-cache"})
