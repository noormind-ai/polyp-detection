"""Follow a box through a run of frames, robust to fast scope motion.

Used by the labeling page to follow a confirmed polyp BACK to the frame where
it first appears (backend/routes/labeling.py, POST .../propagate).

Why not just propagate.py (optical flow, Median Flow): measured 2026-12-23 on a
real recording (batch1/09eb78443894, frames 3611 back), flow lost the box after
ONE frame: the colonoscope jumps tens of pixels between frames at ~15 fps, so
the forward-backward check rejects almost every point (median FB error 76 px).
Template matching on the same frames still found the region with normalised
correlation ~0.83 at shifts of up to 41 px.

So each step tries, in order:
  1. optical flow (propagate._step): precise when motion is small;
  2. template matching in a search window around the last box, at three
     scales (the polyp shrinks going back in time as the scope was farther);
  3. "hold": keep the last box for up to MAX_HOLD frames, to ride out a blurry
     or washed-out frame.
It stops when MAX_HOLD frames in a row fail, the box leaves the picture, or
max_frames is reached. Trailing held frames are dropped, so the last point
returned is the last frame the polyp was really found on.
"""
import cv2
import numpy as np

from backend.services import propagate as flow

NCC_MIN = 0.7          # template match below this is "not found"
MAX_HOLD = 5           # frames in a row with no match before giving up (~0.3 s)
SEARCH = 1.0           # search window margin, as a fraction of the box size
SCALES = (0.88, 1.0, 1.12)
MIN_SIDE = 8           # px (in the frames' own size); smaller boxes end the run


def _clip(box, w, h):
    x1, y1, x2, y2 = box
    return [max(0.0, x1), max(0.0, y1), min(float(w), x2), min(float(h), y2)]


def _template_step(img, tpl, box):
    """Find `tpl` near `box` in `img`. Returns (new_box, ncc) or (None, best_ncc)."""
    h, w = img.shape
    x1, y1, x2, y2 = box
    bw, bh = x2 - x1, y2 - y1
    sx1, sy1 = int(max(0, x1 - SEARCH * bw)), int(max(0, y1 - SEARCH * bh))
    sx2, sy2 = int(min(w, x2 + SEARCH * bw)), int(min(h, y2 + SEARCH * bh))
    win = img[sy1:sy2, sx1:sx2]
    best = (None, -1.0)
    for s in SCALES:
        tw, th = int(round(tpl.shape[1] * s)), int(round(tpl.shape[0] * s))
        if tw < MIN_SIDE or th < MIN_SIDE or tw > win.shape[1] or th > win.shape[0]:
            continue
        t = cv2.resize(tpl, (tw, th), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
        res = cv2.matchTemplate(win, t, cv2.TM_CCOEFF_NORMED)
        _, mx, _, loc = cv2.minMaxLoc(res)
        if mx > best[1]:
            # Keep the box's own size ratio to the template (the template is
            # the box clipped to the image, so usually the same).
            nx1, ny1 = sx1 + loc[0], sy1 + loc[1]
            best = ([float(nx1), float(ny1), float(nx1 + bw * s), float(ny1 + bh * s)], float(mx))
    if best[0] is None or best[1] < NCC_MIN:
        return None, best[1]
    return best


def _crop(img, box):
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    return img[max(0, y1):max(0, y2), max(0, x1):max(0, x2)]


def track(frame_paths: list[str], seed_box: list[float], max_frames: int):
    """Follow `seed_box` (pixels of these frames) from frame_paths[0] onward.

    Returns (points, stopped): points is a list of {offset, box, how, score}
    for frames 1..n (offset = index into frame_paths); `how` is "flow",
    "template" or "hold". stopped is "lost", "limit" or "video edge".
    """
    prev = cv2.imread(frame_paths[0], cv2.IMREAD_GRAYSCALE)
    if prev is None:
        return [], "lost"
    h, w = prev.shape
    box = _clip(seed_box, w, h)
    tpl = _crop(prev, box)
    out, holds = [], 0
    limit = min(max_frames, len(frame_paths) - 1)
    stopped = "video edge" if limit == len(frame_paths) - 1 else "limit"
    for k in range(1, limit + 1):
        nxt = cv2.imread(frame_paths[k], cv2.IMREAD_GRAYSCALE)
        if nxt is None:
            stopped = "lost"
            break
        nb, drift = flow._step(prev, nxt, box)
        how, score = "flow", None
        if nb is None or drift > flow.DRIFT_STOP:
            nb, score = _template_step(nxt, tpl, box)
            how = "template"
        if nb is None:
            holds += 1
            if holds > MAX_HOLD:
                stopped = "lost"
                break
            out.append({"offset": k, "box": list(box), "how": "hold", "score": None})
            continue          # keep comparing against the last good frame
        nb = _clip(nb, w, h)
        if nb[2] - nb[0] < MIN_SIDE or nb[3] - nb[1] < MIN_SIDE:
            stopped = "lost"
            break
        holds = 0
        box = nb
        t = _crop(nxt, box)
        if t.shape[0] >= MIN_SIDE and t.shape[1] >= MIN_SIDE:
            tpl = t
        out.append({"offset": k, "box": list(box), "how": how,
                    "score": round(score, 3) if score is not None else None})
        prev = nxt
    while out and out[-1]["how"] == "hold":
        out.pop()
    return out, stopped
