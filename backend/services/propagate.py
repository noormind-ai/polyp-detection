"""Box propagation, either direction: follow a box frame to frame by optical flow.

Copied unchanged (except this header) from the video-label tool on noormind-iran
(~/noormind/video-label/app/propagate.py), which chose and measured it. Used by
the labeling page (backend/routes/labeling.py) to follow a confirmed polyp
BACK to the frame where it first appears.


WHY FLOW IS THE DEFAULT, NOT SAM2: measured on the bundled demo clips against
ground truth (tools/bench_propagate.py) -- optical flow 20 ms/frame vs.
SAM2-tiny on CPU 3802 ms/frame, ~190x slower, for a slightly *lower* mean IoU
(flow wins on precision; SAM2 wins on persisting through hard stretches, at
that cost). That CPU number is stale as a reason to rule SAM2 out entirely:
noormind-iran got an RTX A2000 on 2026-09-27, so SAM2-on-GPU has never actually
been measured here and may close most of that gap -- torch is not installed on
the server yet, so this is a flagged follow-up (re-run bench_propagate with a
GPU SAM2 engine), not something this deploy assumes either way. Flow stays the
default until that measurement exists, because it is the only currently-proven
number and nothing downstream consumes masks anyway -- the detectors are box
models and every export target is a box format.

What is used instead is Median Flow: sparse Lucas-Kanade tracking of features
inside the box, with the box updated by the MEDIAN displacement and scale of
the surviving features. The median is what makes it robust -- a handful of
features latching onto a passing fold cannot drag the box with them.

The important part is the FORWARD-BACKWARD ERROR. Every point is tracked to the
next frame and then back again; a point that does not land where it started was
never really tracked. That error is both the stopping rule and the per-frame
`drift` score the timeline paints, so the annotator jumps straight to the
suspect frames instead of scrubbing 200 of them looking for the moment it
slipped. This is the cheap substitute for SAM2's quality, and it is the whole
reason short propagation runs with a human checkpoint work.

OpenCV 5 removed the contrib trackers (CSRT/KCF) from the main wheel, so LK --
which is in core and always present -- is also the only option that needs no
extra dependency.
"""
import cv2
import numpy as np

# Below this fraction of features surviving, the track is lost.
MIN_POINTS = 6
# Forward-backward error above this (in pixels) disqualifies a point.
FB_PIXEL_TOL = 2.0
# Normalised drift above this stops the run: the box is no longer trustworthy.
DRIFT_STOP = 0.06

LK_PARAMS = dict(winSize=(21, 21), maxLevel=3,
                 criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))


def _features(gray: np.ndarray, box_px) -> np.ndarray | None:
    """Good features to track, sampled inside the box only."""
    x1, y1, x2, y2 = [int(round(v)) for v in box_px]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(gray.shape[1], x2), min(gray.shape[0], y2)
    if x2 - x1 < 8 or y2 - y1 < 8:
        return None
    roi = gray[y1:y2, x1:x2]
    pts = cv2.goodFeaturesToTrack(roi, maxCorners=120, qualityLevel=0.01,
                                  minDistance=4, blockSize=5)
    if pts is None or len(pts) < MIN_POINTS:
        # Fall back to a dense grid: a smooth, low-texture polyp surface can
        # legitimately yield no corners, and a grid still tracks usably.
        gx, gy = np.meshgrid(
            np.linspace(x1 + 2, x2 - 2, 10),
            np.linspace(y1 + 2, y2 - 2, 10))
        return np.stack([gx.ravel(), gy.ravel()], 1).astype(np.float32)[:, None, :]
    pts = pts.reshape(-1, 2) + np.array([x1, y1], np.float32)
    return pts.astype(np.float32)[:, None, :]


def _step(prev_gray, next_gray, box_px):
    """Propagate one box by one frame. Returns (box, drift) or (None, None)."""
    p0 = _features(prev_gray, box_px)
    if p0 is None:
        return None, None

    p1, st, _ = cv2.calcOpticalFlowPyrLK(prev_gray, next_gray, p0, None, **LK_PARAMS)
    if p1 is None:
        return None, None
    # Track back, and keep only points that return to where they started.
    p0r, st2, _ = cv2.calcOpticalFlowPyrLK(next_gray, prev_gray, p1, None, **LK_PARAMS)
    if p0r is None:
        return None, None

    fb = np.linalg.norm(p0.reshape(-1, 2) - p0r.reshape(-1, 2), axis=1)
    ok = (st.ravel() == 1) & (st2.ravel() == 1) & (fb < FB_PIXEL_TOL)
    if ok.sum() < MIN_POINTS:
        return None, None

    a = p0.reshape(-1, 2)[ok]
    b = p1.reshape(-1, 2)[ok]

    dx = float(np.median(b[:, 0] - a[:, 0]))
    dy = float(np.median(b[:, 1] - a[:, 1]))

    # Scale from the ratio of pairwise distances -- the Median Flow trick.
    scale = 1.0
    if len(a) >= 2:
        da = np.linalg.norm(a[:, None, :] - a[None, :, :], axis=2)
        db = np.linalg.norm(b[:, None, :] - b[None, :, :], axis=2)
        m = da > 1e-3
        if m.any():
            scale = float(np.median(db[m] / da[m]))
            scale = min(max(scale, 0.85), 1.18)  # per-frame sanity clamp

    x1, y1, x2, y2 = box_px
    cx, cy = (x1 + x2) / 2 + dx, (y1 + y2) / 2 + dy
    w, h = (x2 - x1) * scale, (y2 - y1) * scale
    new_box = [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]

    # Drift: median forward-backward error, normalised by the box diagonal so it
    # is comparable across lesion sizes.
    diag = max(1.0, float(np.hypot(x2 - x1, y2 - y1)))
    drift = float(np.median(fb[ok]) / diag)
    return new_box, drift


def propagate(frame_paths: list[str], seed_bbox_norm, n_frames: int,
              width: int, height: int):
    """Propagate a seed box across `frame_paths` (already in walk order).

    frame_paths[0] must be the seed frame. Returns a list of
    {offset, bbox, drift} for each successfully propagated frame, where
    `offset` is the index into frame_paths (1-based; the seed is not returned).

    Stops early when the box is lost or drift exceeds DRIFT_STOP -- a short run
    the annotator checks beats a long run that silently slid onto a fold.
    """
    prev = cv2.imread(frame_paths[0], cv2.IMREAD_GRAYSCALE)
    if prev is None:
        return []

    box_px = [seed_bbox_norm[0] * width, seed_bbox_norm[1] * height,
              seed_bbox_norm[2] * width, seed_bbox_norm[3] * height]

    out = []
    limit = min(n_frames, len(frame_paths) - 1)
    for i in range(1, limit + 1):
        nxt = cv2.imread(frame_paths[i], cv2.IMREAD_GRAYSCALE)
        if nxt is None:
            break
        box_px, drift = _step(prev, nxt, box_px)
        if box_px is None:
            break

        # Clamp into frame; a box that has walked off the edge is finished.
        box_px = [max(0.0, box_px[0]), max(0.0, box_px[1]),
                  min(float(width), box_px[2]), min(float(height), box_px[3])]
        if box_px[2] - box_px[0] < 6 or box_px[3] - box_px[1] < 6:
            break

        out.append({
            "offset": i,
            "bbox": [box_px[0] / width, box_px[1] / height,
                     box_px[2] / width, box_px[3] / height],
            "drift": round(drift, 4),
        })
        if drift > DRIFT_STOP:
            break
        prev = nxt
    return out
