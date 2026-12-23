"""Labeling batches: read-only view of what tools/label_batch.py produced.

Plan: documents/polyp-labeling-plan.md. The batch job writes to the NFS
(POLYP_LABELING_DIR, default /mnt/noormind/polyp-labeling); this route only
reads it, so the job and the app never need to talk to each other.

GET /api/labeling/batches                               every batch, its recordings, their progress
GET /api/labeling/{batch}/{recording_id}/preview/{name}  a crop-check image
GET /api/labeling/{batch}/{recording_id}/frame/{i}       cropped frame i, as the model saw it
GET /api/labeling/{batch}/{recording_id}/scores          top model score per frame (for a timeline)

Only accounts in POLYP_LABELING_USERS (comma-separated, default "fati") may use
it: these are patient frames, and the labels will be one person's work.
"""

import json
import os
import re
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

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
