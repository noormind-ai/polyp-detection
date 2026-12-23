#!/usr/bin/env python3
"""Offline model run over a batch of recorded procedures, for labeling.

Plan and reasoning: documents/polyp-labeling-plan.md (step 1).

For each recording it:
  1. finds the picture area (the camera image without the black border / OSD
     column) from frames sampled across the whole video, and saves preview
     images so a person can confirm the crop before trusting anything else;
  2. decodes the video ONCE, in order, numbering frames 0..N-1 and keeping each
     frame's own timestamp (these files have a variable frame rate, so a frame
     number is the only stable key -- never seek by number);
  3. runs the same model the live app uses, with the same resize steps, but
     keeps every detection down to a low score floor (default 0.05) instead of
     only those above the live threshold, so any threshold can be studied
     later without re-running;
  4. saves every cropped frame as a JPEG, so the labeling page steps through
     exactly the frames the model saw, by the same numbers.

It pauses on its own while a procedure is being recorded, so it never competes
with live detection for the GPU. Runs ON the server; nothing leaves it.

Usage (on noormind-iran, from the repo root):
  venv/bin/python tools/label_batch.py --batch batch1 \
      recordings/f1b4c6d4/09eb78443894.mp4 recordings/30b05d31/5952b9c7db97.mp4 ...

Output, under --out (default /mnt/noormind/polyp-labeling):
  <batch>/batch.json                          what was run, with which settings
  <batch>/<recording_id>/progress.json        status, frame count, speed, ETA
  <batch>/<recording_id>/fov.json             the crop, and every sample it came from
  <batch>/<recording_id>/preview/*.jpg|png    crop check images (see save_previews)
  <batch>/<recording_id>/detections.jsonl     one line per frame: i, t_ms, boxes
  <batch>/<recording_id>/frames/NNNNNN.jpg    the cropped frame, as seen by the model
Boxes are [x1, y1, x2, y2, score] in CROPPED-frame pixels (the frames/ images'
own coordinates times their scale -- see fov.json "frame_scale").
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

# POLYP_REPO lets this run from a copy outside the checkout (e.g. before it is
# pulled on the server) while still importing the live model code.
REPO = Path(os.environ.get("POLYP_REPO") or Path(__file__).resolve().parents[1])
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

DATA_DIR = REPO / "backend" / "data"
DEFAULT_OUT = Path("/mnt/noormind/polyp-labeling")

# --- picture-area detection: a port of frontend/src/lib/fov.ts -------------
# Same constants and same rules, so the crop matches what the live browser
# path computes. Read fov.ts for why each value is what it is.
SAMPLE_WIDTH = 160
LUMA_THRESHOLD = 18
LINE_COVERAGE = 0.30
MIN_AREA_FRACTION = 0.35

# How many frames, spread over the whole video, the crop is estimated from.
# The live app takes the UNION of the first few frames; offline we can do
# better and take the MEDIAN over the whole procedure. Measured on the first
# batch: single dark frames shrink the rect and the odd menu/overlay frame
# widens it to the full 1920 -- a union would take that one outlier, a median
# ignores it.
FOV_SAMPLES = 40

# Detections below this score are dropped; above it, at most MAX_BOXES per
# frame are kept (RT-DETR always emits 300 candidates).
SCORE_FLOOR = 0.05
MAX_BOXES = 10

# Saved frames: longest side, JPEG quality. Enough to see a small polyp,
# ~50 KB a frame.
FRAME_MAX_SIDE = 800
FRAME_JPEG_QUALITY = 85

# A recording counts as live while its metadata says recording/closing and was
# updated this recently -- the same rule (and value) the app uses to decide
# "interrupted" (backend/routes/recordings.py STALE_AFTER_S).
LIVE_STALE_S = 120
LIVE_CHECK_EVERY_S = 5.0
PAUSE_SLEEP_S = 10.0

PROGRESS_EVERY = 50  # frames between progress.json writes


def fov_rect(img: np.ndarray) -> tuple[int, int, int, int] | None:
    """(x, y, w, h) of the picture area in one BGR frame, or None.

    Port of detectFovRect() in frontend/src/lib/fov.ts."""
    import cv2

    h, w = img.shape[:2]
    if not w or not h:
        return None
    sw = min(SAMPLE_WIDTH, w)
    sh = max(1, round(h / w * sw))
    s = cv2.resize(img, (sw, sh), interpolation=cv2.INTER_LINEAR).astype(np.int32)
    b, g, r = s[..., 0], s[..., 1], s[..., 2]
    lum = (r * 299 + g * 587 + b * 114) / 1000
    pad = (r < 40) & (b < 40) & (g >= 50) & (g <= 160)   # unwritten buffer green
    lit = (lum > LUMA_THRESHOLD) & ~pad
    cols = np.where(lit.sum(axis=0) >= LINE_COVERAGE * sh)[0]
    rows = np.where(lit.sum(axis=1) >= LINE_COVERAGE * sw)[0]
    if not len(cols) or not len(rows):
        return None
    kx, ky = w / sw, h / sh
    x = max(0, int(np.floor(cols[0] * kx)))
    y = max(0, int(np.floor(rows[0] * ky)))
    rw = min(w - x, int(np.ceil((cols[-1] + 1) * kx)) - x)
    rh = min(h - y, int(np.ceil((rows[-1] + 1) * ky)) - y)
    if rw <= 0 or rh <= 0 or rw * rh < MIN_AREA_FRACTION * w * h:
        return None
    return (x, y, rw, rh)


def median_rect(rects: list[tuple[int, int, int, int]]) -> tuple[int, int, int, int] | None:
    """Median of each EDGE (not of x/y/w/h), so one odd frame can't move it."""
    if not rects:
        return None
    a = np.array([(x, y, x + w, y + h) for x, y, w, h in rects])
    x0, y0 = np.floor(np.median(a[:, :2], axis=0)).astype(int)
    x1, y1 = np.ceil(np.median(a[:, 2:], axis=0)).astype(int)
    return (int(x0), int(y0), int(x1 - x0), int(y1 - y0))


# --- live-session guard -----------------------------------------------------
def live_recording_active(data_dir: Path = DATA_DIR, now: float | None = None) -> bool:
    """True while any procedure is being recorded right now."""
    now = time.time() if now is None else now
    for f in glob.glob(str(data_dir / "recordings" / "*" / "*.json")):
        try:
            m = json.loads(Path(f).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if m.get("status") in ("recording", "closing") and \
                now - (m.get("updated_at") or 0) < LIVE_STALE_S:
            return True
    return False


# --- model ------------------------------------------------------------------
def fit_for_model(img: np.ndarray, side: int) -> tuple[np.ndarray, float]:
    """Area-average shrink to the model's side before its own resize.

    Same as backend/routes/webrtc_infer._fit_for_model (copied, not imported:
    importing that module pulls in aiortc and the whole WebRTC route)."""
    import cv2

    h, w = img.shape[:2]
    if max(h, w) <= side:
        return img, 1.0
    r = side / max(h, w)
    small = cv2.resize(img, (max(1, round(w * r)), max(1, round(h * r))),
                       interpolation=cv2.INTER_AREA)
    return small, w / small.shape[1]


class Model:
    """The live model, through backend.services.local_cpu's own session,
    resize and decode -- only the score threshold differs."""

    def __init__(self, name: str, floor: float):
        from backend.services import local_cpu as lc
        if name not in lc.RTDETR:
            raise SystemExit(f"only RT-DETR models are supported here, got {name!r}")
        self.lc = lc
        self.name = name
        self.floor = floor
        self.imgsz = lc.MODELS[name][4]
        self.live_conf = lc.MODELS[name][3]
        self.sess = lc._session(name)
        self.input_name = self.sess.get_inputs()[0].name

    def input_tensor(self, crop: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
        small, k = fit_for_model(crop, self.imgsz)
        return self.lc._stretch(small, self.imgsz), small, k

    def predict(self, crop: np.ndarray) -> list[list[float]]:
        x, small, k = self.input_tensor(crop)
        out = self.sess.run(None, {self.input_name: x})[0]
        xyxy, conf = self.lc._decode_rtdetr(out, self.floor, small.shape[1], small.shape[0])
        order = np.argsort(-conf)[:MAX_BOXES]
        return [[round(float(v) * k, 1) for v in xyxy[j]] + [round(float(conf[j]), 3)]
                for j in order]


def tensor_to_image(x: np.ndarray) -> np.ndarray:
    """The exact model input back as a BGR uint8 image (for the preview)."""
    return (x[0].transpose(1, 2, 0)[:, :, ::-1] * 255).round().astype(np.uint8)


# --- per-recording work -----------------------------------------------------
def write_json(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def estimate_fov(video: Path, out: Path) -> dict:
    import cv2

    cap = cv2.VideoCapture(str(video))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    samples = []
    # Seeking is fine HERE: which exact frame we sample doesn't matter.
    for i in np.linspace(0, max(0, n - 1), FOV_SAMPLES).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
        ok, f = cap.read()
        if ok:
            samples.append({"i": int(i), "rect": fov_rect(f)})
    cap.release()
    rect = median_rect([s["rect"] for s in samples if s["rect"]]) or (0, 0, W, H)
    x, y, w, h = rect
    info = {
        "frame_w": W, "frame_h": H, "frames_reported": n,
        "rect": {"x": x, "y": y, "w": w, "h": h},
        "trimmed_fraction": round(1 - (w * h) / (W * H), 4) if W and H else 0,
        "method": f"median of {FOV_SAMPLES} samples, fov.ts rules",
        "frame_scale": round(min(1.0, FRAME_MAX_SIDE / max(w, h)), 6),
        "samples": samples,
    }
    write_json(out / "fov.json", info)
    return info


def save_previews(video: Path, out: Path, fov: dict, model: Model, n_inputs: int = 12) -> None:
    """Images that let a person confirm the preprocessing:
      sample_NN.jpg  full frame, picture area outlined (green), 6 spread samples
      input_NNNN.png the EXACT model input for the first n_inputs frames
    """
    import cv2

    pv = out / "preview"
    pv.mkdir(parents=True, exist_ok=True)
    r = fov["rect"]
    cap = cv2.VideoCapture(str(video))
    for k, s in enumerate(fov["samples"][::max(1, len(fov["samples"]) // 6)][:6]):
        cap.set(cv2.CAP_PROP_POS_FRAMES, s["i"])
        ok, f = cap.read()
        if not ok:
            continue
        cv2.rectangle(f, (r["x"], r["y"]), (r["x"] + r["w"] - 1, r["y"] + r["h"] - 1), (0, 255, 0), 4)
        scale = 960 / f.shape[1]
        f = cv2.resize(f, (960, round(f.shape[0] * scale)), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(pv / f"sample_{k:02d}_frame{s['i']}.jpg"), f, [cv2.IMWRITE_JPEG_QUALITY, 85])
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    for i in range(n_inputs):
        ok, f = cap.read()
        if not ok:
            break
        crop = f[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]]
        x, _, _ = model.input_tensor(crop)
        cv2.imwrite(str(pv / f"input_{i:04d}.png"), tensor_to_image(x))
    cap.release()


def run_one(video: Path, out: Path, model: Model, guard=live_recording_active) -> None:
    import cv2

    out.mkdir(parents=True, exist_ok=True)
    prog = {"recording": video.stem, "video": str(video), "status": "preparing",
            "frame": 0, "total": 0, "fps": 0.0, "eta_s": None,
            "started_at": time.time(), "updated_at": time.time(), "message": ""}
    write_json(out / "progress.json", prog)

    fov = estimate_fov(video, out)
    save_previews(video, out, fov, model)
    r = fov["rect"]
    scale = fov["frame_scale"]
    frames_dir = out / "frames"
    frames_dir.mkdir(exist_ok=True)

    cap = cv2.VideoCapture(str(video))
    prog.update(status="running", total=fov["frames_reported"])
    write_json(out / "progress.json", prog)

    busy_frames, last_check, i = 0.0, 0.0, 0
    with open(out / "detections.jsonl.tmp", "w", encoding="utf-8") as det:
        while True:
            now = time.time()
            if now - last_check >= LIVE_CHECK_EVERY_S:
                last_check = now
                while guard():
                    prog.update(status="paused", updated_at=time.time(),
                                message="a procedure is being recorded; waiting")
                    write_json(out / "progress.json", prog)
                    time.sleep(PAUSE_SLEEP_S)  # speed counts busy time only
                if prog["status"] == "paused":
                    prog.update(status="running", message="")

            t0 = time.time()
            ok, f = cap.read()
            if not ok:
                break
            t_ms = round(cap.get(cv2.CAP_PROP_POS_MSEC), 1)
            crop = f[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]]
            boxes = model.predict(crop)
            det.write(json.dumps({"i": i, "t_ms": t_ms, "boxes": boxes}) + "\n")
            small = crop if scale >= 1 else cv2.resize(
                crop, (round(crop.shape[1] * scale), round(crop.shape[0] * scale)),
                interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(frames_dir / f"{i:06d}.jpg"), small,
                        [cv2.IMWRITE_JPEG_QUALITY, FRAME_JPEG_QUALITY])
            busy_frames += time.time() - t0
            i += 1
            if i % PROGRESS_EVERY == 0:
                fps = i / max(1e-6, busy_frames)
                left = max(0, prog["total"] - i)
                prog.update(frame=i, fps=round(fps, 1), eta_s=round(left / fps) if fps else None,
                            updated_at=time.time())
                write_json(out / "progress.json", prog)
    cap.release()
    os.replace(out / "detections.jsonl.tmp", out / "detections.jsonl")
    prog.update(status="done", frame=i, total=i, eta_s=0, updated_at=time.time(),
                fps=round(i / max(1e-6, busy_frames), 1))
    write_json(out / "progress.json", prog)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("videos", nargs="+", help="paths relative to backend/data/")
    ap.add_argument("--batch", required=True, help="batch name, e.g. batch1")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--model", default="rtdetr")
    ap.add_argument("--floor", type=float, default=SCORE_FLOOR)
    ap.add_argument("--redo", action="store_true", help="re-run recordings already done")
    a = ap.parse_args(argv)

    out = a.out / a.batch
    out.mkdir(parents=True, exist_ok=True)
    model = Model(a.model, a.floor)
    recs = []
    for v in a.videos:
        p = (DATA_DIR / v)
        meta = json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))
        recs.append({"case_id": meta["case_id"], "recording_id": meta["id"], "path": v,
                     "started_at": meta.get("started_at"), "duration_ms": meta.get("duration_ms")})
    write_json(out / "batch.json", {
        "batch": a.batch, "created_at": time.time(), "model": a.model,
        "model_file": model.lc.MODELS[a.model][0], "imgsz": model.imgsz,
        "live_threshold": model.live_conf, "score_floor": a.floor, "max_boxes": MAX_BOXES,
        "recordings": recs,
    })
    for v, rec in zip(a.videos, recs):
        rd = out / rec["recording_id"]
        pf = rd / "progress.json"
        if not a.redo and pf.exists() and json.loads(pf.read_text())["status"] == "done":
            print(f"skip {rec['recording_id']} (done)", flush=True)
            continue
        # Mark the rest as queued, so the page shows the whole batch at once.
        for later in recs:
            lp = out / later["recording_id"] / "progress.json"
            if not lp.exists():
                lp.parent.mkdir(parents=True, exist_ok=True)
                write_json(lp, {"recording": later["recording_id"], "status": "queued",
                                "frame": 0, "total": 0, "fps": 0.0, "eta_s": None})
        print(f"run {rec['recording_id']}", flush=True)
        try:
            run_one(DATA_DIR / v, rd, model)
        except Exception as e:  # one bad video must not stop the batch
            write_json(pf, {"recording": rec["recording_id"], "status": "error",
                            "message": repr(e), "updated_at": time.time()})
            print(f"error {rec['recording_id']}: {e!r}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
