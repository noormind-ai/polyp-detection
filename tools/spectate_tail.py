"""Stopgap spectator view for WebRTC sessions: video only, from the recording
file the live backend is already writing. Runs as its OWN process, so it can
be started without restarting (and interrupting) the live backend.

Why it exists: until backend/routes/webrtc_infer.py mirrors frames to
spectate_bus (commit a6bb1d5), a WebRTC session is invisible to the normal
spectator page. That fix needs a backend restart. This needs none -- it only
reads files from disk. Delete it once the backend fix is live.

What it can and cannot show:
  - The recording's own video, untouched (full recorded size and quality):
    the fragments are passed straight to the browser, which plays them with
    Media Source Extensions. Nothing is decoded or re-encoded here, so it
    costs the box almost no CPU.
  - Delay of one recorder fragment: a fragment only lands on disk when the
    next keyframe starts, every GOP=60 frames (webrtc_recorder.py). At the
    ~6 fps measured live on 2026-12-02 that is 10-15 s. That is the floor for
    this approach; only the backend fix gets below it.
  - No detection boxes: those exist only inside the live backend's memory.
  - Only while the server is recording. Recording pauses when the scope is
    out of the body, and the picture freezes then.

How it reads a file that is still being written: the file is ftyp + moov
(the "init" part, at the very start) then moof+mdat pairs, one per
fragment. Each tick it walks the top-level box headers from where it last
stopped (8-16 bytes read per box, the payload skipped) and sends every
complete new fragment. A fragment always starts on a keyframe, so a viewer
joining late can start from any one of them.

Access: same sign-in cookie and the same POLYP_SPECTATOR_USERS allowlist as
the normal spectator page (backend/auth.py), so run it with backend/.env.

Run:  uvicorn tools.spectate_tail:app --host 127.0.0.1 --port 19005
(from the repo root, PYTHONPATH must reach the `backend` package.)
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import HTMLResponse, JSONResponse

from backend import auth

log = logging.getLogger("spectate_tail")

REC_DIR = Path(os.environ.get(
    "SPECTATE_TAIL_REC_DIR",
    Path(__file__).resolve().parents[1] / "backend" / "data" / "recordings"))
# A recording file not written for this long is treated as "not live". Must
# be well over one fragment (10-15 s at ~6 fps), or a healthy recording
# flickers to "waiting" between fragments.
LIVE_WITHIN_S = 45.0
POLL_S = 0.5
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


def codec_string(init: bytes) -> str:
    """The MSE codec id ("avc1.PPCCLL") from the avcC box in the init part:
    profile, constraint flags and level are its bytes 1-3. Falls back to a
    common High-profile id if the box is somehow not found."""
    i = init.find(b"avcC")
    if i < 0 or i + 8 > len(init):
        return "avc1.640028"
    b = init[i + 5:i + 8]
    return "avc1." + b.hex().upper()


class FragmentReader:
    """Reads one recording file: its init part once, then each complete new
    fragment (moof+mdat bytes) as it lands."""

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
                out.append(f.read(b - a))
        return out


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
        return JSONResponse(
            {"error": "sign in to the polyp app first (same browser), with a spectator account"}, 403)
    return {"rooms": live_cases()}


@app.websocket("/ws/{case_id}")
async def watch(ws: WebSocket, case_id: str):
    """Messages down: text {"status": "live"|"waiting"}, text {"codec": ...}
    followed by one binary init part (again whenever the recording file
    changes), then one binary message per fragment."""
    await ws.accept()
    user = _user(ws.cookies)
    if not user or not _SAFE_ID.match(case_id):
        await ws.close(code=1008, reason="not authorised to spectate")
        return
    log.info("tail spectate opened | case=%s | user=%s", case_id, user)
    reader: FragmentReader | None = None
    init_sent_for: Path | None = None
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
            if init_sent_for != path:
                await ws.send_text(json.dumps({"codec": codec_string(reader.init)}))
                await ws.send_bytes(reader.init)
                init_sent_for = path
            await status("live")
            for frag in frags:
                await ws.send_bytes(frag)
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
video{max-width:100%;max-height:85vh;display:block;margin:auto;background:#000}
#st{font-weight:600}
li{margin:6px 0}
</style></head><body>
<header><b>Live spectator</b><span id="st"></span>
<span id="note">Video only, about 10-15 s behind live. No detection boxes in this view.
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
  m.innerHTML='<p><a href="./">&larr; all cases</a> &nbsp; Case '+caseId+'</p><video id="v" muted autoplay playsinline controls></video>';
  const v=document.getElementById("v");
  let sb=null, queue=[];
  // One MediaSource per recording file; a new {"codec"} message means a new
  // file, so start a fresh one. "sequence" mode lays fragments end to end
  // from 0, so a viewer joining mid-recording needs no timestamp maths.
  function setup(codec){
    sb=null; queue=[];
    const ms=new MediaSource();
    v.src=URL.createObjectURL(ms);
    ms.addEventListener("sourceopen",()=>{
      const type='video/mp4; codecs="'+codec+'"';
      if(!MediaSource.isTypeSupported(type)){st.textContent="This browser cannot play "+type;return;}
      sb=ms.addSourceBuffer(type); sb.mode="sequence";
      sb.addEventListener("updateend",pump); pump();
    },{once:true});
  }
  function pump(){
    if(!sb||sb.updating) return;
    if(queue.length){
      const b=v.buffered, endBefore=b.length?b.end(b.length-1):0;
      sb.appendBuffer(queue.shift());
      // Still playing an older fragment when a new one lands = falling
      // behind: jump to the start of the new one instead of drifting.
      if(endBefore && v.currentTime < endBefore-1) v.currentTime=endBefore;
      v.play().catch(()=>{});
      return;
    }
    // Keep memory flat on a long procedure: drop what is well behind us.
    const b=v.buffered;
    if(b.length && v.currentTime-b.start(0)>60) sb.remove(b.start(0), v.currentTime-30);
  }
  const proto=location.protocol==="https:"?"wss:":"ws:";
  const ws=new WebSocket(proto+"//"+location.host+location.pathname.replace(/[^/]*$/,"")+"ws/"+encodeURIComponent(caseId));
  ws.binaryType="arraybuffer";
  ws.onmessage=e=>{
    if(typeof e.data==="string"){const d=JSON.parse(e.data);
      if(d.codec){setup(d.codec);return;}
      st.textContent=d.status==="live"?"LIVE (10-15 s behind)":"Waiting for recording...";return;}
    queue.push(e.data); pump();
  };
  ws.onclose=e=>{st.textContent=e.code===1008?"Not allowed: sign in to the polyp app first, with a spectator account":"Disconnected, reconnecting...";
    if(e.code!==1008)setTimeout(watch,2000);};
}
caseId?watch():lobby();
</script></body></html>"""


@app.get("/")
async def page():
    return HTMLResponse(PAGE, headers={"Cache-Control": "no-cache"})
