"""Labeling batches: what tools/label_batch.py produced, and the labels made on it.

Plan: documents/polyp-labeling-plan.md. The batch job writes to the NFS
(POLYP_LABELING_DIR, default /mnt/noormind/polyp-labeling); this route reads
it, and writes only labels.json next to it, so the job and the app never need
to talk to each other.

GET /api/labeling/batches                               every batch, its recordings, their progress
GET /api/labeling/{batch}/{recording_id}/preview/{name}  a crop-check image
GET /api/labeling/{batch}/{recording_id}/frame/{i}       cropped frame i, as the model saw it
GET /api/labeling/{batch}/{recording_id}/scores          top model score per frame (for a timeline)
GET /api/labeling/{batch}/{recording_id}/detections      every frame's timestamp and boxes (for the overlay)
GET/PUT /api/labeling/{batch}/{recording_id}/labels      the labeler's decisions (labels.json, the only file written)
POST /api/labeling/{batch}/{recording_id}/propagate      follow a box back (or forward) by optical flow

Coordinates: every box here is [x1, y1, x2, y2] in CROPPED full-resolution
pixels (the picture area fov.json "rect" cut out of the original frame), the
same space the model's boxes are in. Add rect.x / rect.y to place one on the
original video.

Only accounts in POLYP_LABELING_USERS (comma-separated, default "fati") may use
it: these are patient frames, and the labels will be one person's work.
"""

import gzip
import json
import os
import re
import time
from pathlib import Path

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from backend.services import propagate as flow

from backend.routes.auth import require_user

router = APIRouter(prefix="/labeling")

_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")


def labeling_dir() -> Path:
    return Path(os.environ.get("POLYP_LABELING_DIR", "/mnt/noormind/polyp-labeling"))


def allowed_users() -> set[str]:
    raw = os.environ.get("POLYP_LABELING_USERS", "fati")
    return {u.strip() for u in raw.split(",") if u.strip()}


def require_labeler(user: str = Depends(require_user)) -> str:
    if user not in allowed_users():
        raise HTTPException(status_code=403, detail="This account cannot open labeling.")
    return user


def _safe(name: str, label: str) -> str:
    if not _NAME.match(name) or name.startswith("."):
        raise HTTPException(status_code=400, detail=f"bad {label}")
    return name


def _rec_dir(batch: str, recording_id: str) -> Path:
    d = labeling_dir() / _safe(batch, "batch") / _safe(recording_id, "recording_id")
    if not d.is_dir():
        raise HTTPException(status_code=404, detail="no such recording in this batch")
    return d


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


@router.get("/batches")
def list_batches(user: str = Depends(require_labeler)):
    root = labeling_dir()
    out = []
    for bf in sorted(root.glob("*/batch.json")) if root.is_dir() else []:
        batch = _read_json(bf)
        if not batch:
            continue
        recs = []
        for r in batch.get("recordings", []):
            d = bf.parent / r["recording_id"]
            fov = _read_json(d / "fov.json") or {}
            pv = d / "preview"
            recs.append({
                **r,
                "progress": _read_json(d / "progress.json") or {"status": "queued"},
                "fov": {k: fov[k] for k in ("rect", "trimmed_fraction", "frame_w", "frame_h",
                                             "method", "frame_scale") if k in fov},
                "previews": sorted(p.name for p in pv.iterdir()) if pv.is_dir() else [],
            })
        out.append({**{k: v for k, v in batch.items() if k != "recordings"},
                    "recordings": recs})
    out.sort(key=lambda b: b.get("created_at", 0), reverse=True)
    return out


@router.get("/{batch}/{recording_id}/preview/{name}")
def get_preview(batch: str, recording_id: str, name: str, user: str = Depends(require_labeler)):
    p = _rec_dir(batch, recording_id) / "preview" / _safe(name, "name")
    if not p.is_file():
        raise HTTPException(status_code=404, detail="no such preview")
    return FileResponse(p)


@router.get("/{batch}/{recording_id}/frame/{i}")
def get_frame(batch: str, recording_id: str, i: int, user: str = Depends(require_labeler)):
    if i < 0:
        raise HTTPException(status_code=400, detail="bad frame number")
    p = _rec_dir(batch, recording_id) / "frames" / f"{i:06d}.jpg"
    if not p.is_file():
        raise HTTPException(status_code=404, detail="no such frame")
    return FileResponse(p, media_type="image/jpeg",
                        headers={"Cache-Control": "private, max-age=86400"})


@router.get("/{batch}/{recording_id}/scores")
def get_scores(batch: str, recording_id: str, user: str = Depends(require_labeler)):
    """Top score per frame, compact. Empty until that recording is done (the
    job only renames detections.jsonl into place when the whole video is in)."""
    p = _rec_dir(batch, recording_id) / "detections.jsonl"
    t_ms, top = [], []
    if p.is_file():
        with open(p, encoding="utf-8") as f:
            for line in f:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                t_ms.append(d["t_ms"])
                top.append(max((b[4] for b in d["boxes"]), default=0.0))
    return {"t_ms": t_ms, "top": top}



@router.get("/{batch}/{recording_id}/detections")
def get_detections(batch: str, recording_id: str, request: Request,
                   user: str = Depends(require_labeler)):
    """Every frame: t_ms[i] and boxes[i] (each [x1, y1, x2, y2, score]), plus
    the crop. About 1 MB of JSON per 15 min, gzipped when the browser accepts it."""
    d = _rec_dir(batch, recording_id)
    p = d / "detections.jsonl"
    t_ms, boxes = [], []
    if p.is_file():
        with open(p, encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                t_ms.append(row["t_ms"])
                boxes.append(row["boxes"])
    fov = _read_json(d / "fov.json") or {}
    batch_info = _read_json(d.parent / "batch.json") or {}
    body = json.dumps({
        "t_ms": t_ms, "boxes": boxes,
        "rect": fov.get("rect"), "frame_w": fov.get("frame_w"), "frame_h": fov.get("frame_h"),
        "live_threshold": batch_info.get("live_threshold"),
        "score_floor": batch_info.get("score_floor"),
    }, separators=(",", ":")).encode()
    headers = {"Cache-Control": "private, no-cache"}
    if "gzip" in request.headers.get("accept-encoding", ""):
        body = gzip.compress(body, 5)
        headers["Content-Encoding"] = "gzip"
    return Response(body, media_type="application/json", headers=headers)


MAX_LABELS_BYTES = 2_000_000


@router.get("/{batch}/{recording_id}/labels")
def get_labels(batch: str, recording_id: str, user: str = Depends(require_labeler)):
    return _read_json(_rec_dir(batch, recording_id) / "labels.json") or {"polyps": []}


@router.put("/{batch}/{recording_id}/labels")
def put_labels(batch: str, recording_id: str, labels: dict = Body(...),
               user: str = Depends(require_labeler)):
    """Replace the whole labels file. The page saves after every change, so the
    file is always the labeler's latest state. Written to a temp file and then
    renamed, so a crash mid-write never leaves half a file."""
    d = _rec_dir(batch, recording_id)
    if not isinstance(labels.get("polyps"), list):
        raise HTTPException(status_code=400, detail="labels need a polyps list")
    labels = {**labels, "updated_at": time.time(), "updated_by": user}
    data = json.dumps(labels, ensure_ascii=False, indent=1)
    if len(data) > MAX_LABELS_BYTES:
        raise HTTPException(status_code=413, detail="labels too large")
    tmp = d / "labels.json.tmp"
    tmp.write_text(data, encoding="utf-8")
    os.replace(tmp, d / "labels.json")
    return {"ok": True, "updated_at": labels["updated_at"]}


class PropagateIn(BaseModel):
    frame: int = Field(ge=0)
    box: list[float] = Field(min_length=4, max_length=4)   # cropped full-res px
    direction: int = -1                                     # -1 back in time, +1 forward
    max_frames: int = Field(default=900, ge=1, le=3000)     # 900 = about 1 min at 15 fps


@router.post("/{batch}/{recording_id}/propagate")
def propagate_box(batch: str, recording_id: str, body: PropagateIn,
                  user: str = Depends(require_labeler)):
    """Follow a box frame by frame from `frame` until optical flow loses it.

    Runs on the saved frames/ JPEGs, so frame numbers are exactly the model's.
    Going back, the last frame returned is the tracker's guess for where the
    polyp first appears: a suggestion the labeler checks, not a label.
    A plain def, so FastAPI runs it in a worker thread and a long track never
    blocks live traffic."""
    d = _rec_dir(batch, recording_id)
    fov = _read_json(d / "fov.json") or {}
    rect = fov.get("rect") or {}
    scale = float(fov.get("frame_scale") or 1.0)
    W, H = round(rect.get("w", 0) * scale), round(rect.get("h", 0) * scale)
    if W <= 0 or H <= 0:
        raise HTTPException(status_code=409, detail="no crop for this recording yet")
    step = -1 if body.direction < 0 else 1
    paths: list[str] = []
    i = body.frame
    while len(paths) <= body.max_frames and i >= 0:
        p = d / "frames" / f"{i:06d}.jpg"
        if not p.is_file():
            break
        paths.append(str(p))
        i += step
    if not paths:
        raise HTTPException(status_code=404, detail="no such frame")
    x1, y1, x2, y2 = body.box
    seed = [x1 * scale / W, y1 * scale / H, x2 * scale / W, y2 * scale / H]
    out = flow.propagate(paths, seed, body.max_frames, W, H)
    k = lambda v, side: round(v * side / scale, 1)  # noqa: E731  normalised -> cropped full-res px
    track = [{"i": body.frame + step * o["offset"],
              "box": [k(o["bbox"][0], W), k(o["bbox"][1], H), k(o["bbox"][2], W), k(o["bbox"][3], H)],
              "drift": o["drift"]} for o in out]
    if len(track) >= body.max_frames:
        stopped = "limit"
    elif len(track) >= len(paths) - 1:
        stopped = "video edge"
    else:
        stopped = "lost"
    return {"from": body.frame, "direction": step, "track": track, "stopped": stopped}
