"""Auto-capture rules for WebRTC mode, decided on the server.

Which inferred frames get filed for offline review. A port of the browser's
maybeAutoCapture / flushBest / frameScore (LiveCameraPlayer.tsx) -- same
constants, same two captures per appearance (ADR 0005) -- plus the optional
persistence filter from lib/temporal.ts, so the server files exactly what the
doctor's screen would have shown.

Why here and not in the browser: in WebRTC mode only the server holds the
frame the boxes were computed on. Deciding in the browser meant scoring
sharpness on the browser's own (later) picture, a round trip per capture
that could miss the server's frame ring, and boxes saved in the browser's
size over an image in the server's size.

Pure logic, no I/O: step() is fed one inferred frame and returns the captures
to file. backend/routes/webrtc_infer.py does the filing, off the event loop.
Unit-tested in backend/tests/test_auto_capture.py.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

# --- Same values as LiveCameraPlayer.tsx; see the tier comments there. ---
# A gap shorter than this is the same appearance (the detector drops the odd
# frame on a lesion that never left the screen).
DETECTION_GAP_S = 1.0
# "best" waits this long AND this many detections before its first filing.
FILE_MIN_S = 1.0
FILE_MIN_HITS = 2
# A lesion still on screen gets a fresh "best" this often.
REFRESH_S = 8.0
# frameScore weights and the sharpness that counts as fully in focus.
W_SHARP, W_CONF, W_SIZE = 0.5, 0.3, 0.2
SHARP_REF = 30.0
# frameQuality.ts measures on a copy no larger than this.
QUALITY_MAX_DIM = 160

# lib/temporal.ts
TEMPORAL_LEVELS = {"gentle": (2, 3), "medium": (3, 5), "strong": (4, 7)}
IOU_MATCH = 0.25


def sharpness(bgr: np.ndarray) -> float:
    """Mean Sobel gradient magnitude on a <=160px grey copy: frameQuality.ts's
    `gradmean` (Pertuz GRA1). Same downscale rule, same 3x3 Sobel, same
    reflect-101 border, so SHARP_REF means the same thing on both sides."""
    import cv2
    h, w = bgr.shape[:2]
    if not h or not w:
        return 0.0
    r = QUALITY_MAX_DIM / max(h, w) if max(h, w) > QUALITY_MAX_DIM else 1.0
    small = bgr if r == 1.0 else cv2.resize(
        bgr, (max(1, round(w * r)), max(1, round(h * r))), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3, borderType=cv2.BORDER_REFLECT_101)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3, borderType=cv2.BORDER_REFLECT_101)
    return float(np.sqrt(gx * gx + gy * gy).mean())


def frame_score(sharp: float, boxes: list, frame_w: int, frame_h: int) -> float:
    """frameScore: the clearest look wins -- sharpness, then confidence, then
    how far across the frame the lesion reaches."""
    conf = max((float(b.get("conf", 0)) for b in boxes), default=0.0)
    area = 0.0
    for b in boxes:
        x1, y1, x2, y2 = b["bbox"]
        area = max(area, max(0.0, x2 - x1) * max(0.0, y2 - y1))
    frame_area = frame_w * frame_h
    size = min(1.0, (area / frame_area) ** 0.5) if frame_area > 0 else 0.0
    return W_SHARP * min(1.0, sharp / SHARP_REF) + W_CONF * conf + W_SIZE * size


def _iou(a, b) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    if inter <= 0:
        return 0.0
    union = (max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
             + max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1]) - inter)
    return inter / union if union > 0 else 0.0


class TemporalGate:
    """lib/temporal.ts's TemporalGate ("heuristic" mode), line for line: a box
    is shown once its track was hit on `need` of the last `of` frames."""

    def __init__(self, level: str = "gentle") -> None:
        self.level = level if level in TEMPORAL_LEVELS else "gentle"
        self.tracks: list[dict] = []

    def set_level(self, level: str) -> None:
        level = level if level in TEMPORAL_LEVELS else "gentle"
        if level != self.level:
            self.level = level
            self.tracks = []

    def filter(self, boxes: list) -> list:
        need, of = TEMPORAL_LEVELS[self.level]
        matched = [False] * len(self.tracks)
        for b in boxes:
            best, best_iou = -1, IOU_MATCH
            for i, t in enumerate(self.tracks):
                if matched[i]:
                    continue
                v = _iou(t["box"]["bbox"], b["bbox"])
                if v >= best_iou:
                    best, best_iou = i, v
            if best >= 0:
                matched[best] = True
                self.tracks[best]["box"] = b
                self.tracks[best]["hits"].append(True)
            else:
                self.tracks.append({"box": b, "hits": [True]})
                matched.append(True)
        for i, t in enumerate(self.tracks):
            if not matched[i]:
                t["hits"].append(False)
            if len(t["hits"]) > of:
                t["hits"].pop(0)
        self.tracks = [t for t in self.tracks if any(t["hits"])]
        out = []
        for b in boxes:
            t = next((tr for tr in self.tracks if _iou(tr["box"]["bbox"], b["bbox"]) >= IOU_MATCH), None)
            hits = sum(t["hits"]) if t else 1
            if hits >= need:
                out.append(b)
        return out


@dataclass
class CaptureSettings:
    """The browser's switches, re-sent whenever one changes."""
    # "Procedure started" in the browser. Off = file nothing (detection itself
    # keeps running and drawing).
    enabled: bool = False
    case_id: str = ""
    # The confidence slider: boxes below it are not drawn, so not filed.
    conf_min: float = 0.0
    # lib/temporal.ts mode: "off" (default) or "heuristic". Anything else is
    # treated as off -- "bytetrack" is no longer offered (see temporal.ts).
    temporal: str = "off"
    temporal_level: str = "gentle"

    @classmethod
    def from_msg(cls, msg: dict) -> "CaptureSettings":
        try:
            conf_min = min(1.0, max(0.0, float(msg.get("conf_min", 0))))
        except (TypeError, ValueError):
            conf_min = 0.0
        return cls(enabled=bool(msg.get("enabled")),
                   case_id=str(msg.get("case_id") or "")[:64],
                   conf_min=conf_min,
                   temporal="heuristic" if msg.get("temporal") == "heuristic" else "off",
                   temporal_level=str(msg.get("temporal_level") or "gentle"))


@dataclass
class Capture:
    """One frame to file. `meta` is passed through untouched (the route puts
    the recording id and offset there)."""
    kind: str  # "first" | "best"
    img: Any
    boxes: list
    meta: Any = None


@dataclass
class _Best:
    score: float
    img: Any
    boxes: list
    meta: Any


@dataclass
class AutoCapture:
    settings: CaptureSettings = field(default_factory=CaptureSettings)
    temporal: TemporalGate = field(default_factory=TemporalGate)
    in_episode: bool = False
    episode_start: float = 0.0
    last_detection: float = 0.0
    hits: int = 0
    filed: bool = False
    last_filed: float = 0.0
    best: _Best | None = None

    def configure(self, s: CaptureSettings) -> None:
        if s.temporal != self.settings.temporal:
            self.temporal.tracks = []
        self.temporal.set_level(s.temporal_level)
        if not s.enabled or s.case_id != self.settings.case_id:
            # Stopped, or a new patient: an appearance never spans either.
            self._reset()
        self.settings = s

    def shown(self, boxes: list) -> list:
        """What the doctor's screen draws: the confidence slider, then the
        optional persistence filter. Call once per inferred frame, in order --
        the persistence filter counts frames."""
        out = [b for b in boxes if float(b.get("conf", 0)) >= self.settings.conf_min]
        if self.settings.temporal == "heuristic":
            out = self.temporal.filter(out)
        return out

    def step(self, boxes: list, img, now: float, meta: Any = None,
             sharp: float | None = None) -> list[Capture]:
        """Feed one inferred frame's SHOWN boxes (see shown()); [] when the
        frame had none or the scope is outside. Returns what to file now.

        `sharp` lets a caller pass a precomputed sharpness (tests); otherwise
        it is measured here, and only for frames that have boxes."""
        if not self.settings.enabled:
            return []
        out: list[Capture] = []
        if not boxes or img is None:
            # The appearance is over once the detector has been quiet longer
            # than one dropped frame. Its best frame is still filed: the 1 s
            # window only ever DELAYS a capture; FILE_MIN_HITS is the only
            # thing that suppresses one.
            if self.in_episode and now - self.last_detection > DETECTION_GAP_S:
                if self.hits >= FILE_MIN_HITS:
                    self._flush(now, "best", out)
                self._reset()
            return out

        self.last_detection = now
        if not self.in_episode:
            self.in_episode, self.episode_start = True, now
            self.hits, self.filed, self.best = 0, False, None
        self.hits += 1

        h, w = img.shape[:2]
        if sharp is None:
            sharp = sharpness(img)
        score = frame_score(sharp, boxes, w, h)
        if self.best is None or score > self.best.score:
            self.best = _Best(score, img, boxes, meta)

        # "first": the very first frame of an appearance, at once. The alert
        # sounds on the first drawn box, so there must be something behind it
        # for a reviewer to look at.
        if self.hits == 1:
            out.append(Capture("first", img, boxes, meta))

        if self.hits < FILE_MIN_HITS:
            return out
        due = (now - self.last_filed >= REFRESH_S) if self.filed else (now - self.episode_start >= FILE_MIN_S)
        if due:
            self._flush(now, "best", out)
        return out

    def _flush(self, now: float, kind: str, out: list) -> None:
        if self.best is None:
            return
        out.append(Capture(kind, self.best.img, self.best.boxes, self.best.meta))
        self.filed, self.last_filed = True, now
        self.best = None  # a refresh picks a fresh best, not this one again

    def _reset(self) -> None:
        self.in_episode, self.hits, self.filed, self.best = False, 0, False, None
