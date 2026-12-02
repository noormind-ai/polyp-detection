"""Inside-vs-outside-the-colon gate, server side (WebRTC mode).

A straight port of frontend/src/lib/inBody.ts -- same features, same
constants, same scoring, same dwell -- so the two transports call in/out the
same way. That file carries the reasoning and the measurements behind every
number; it is not repeated here. If you change a constant, change it in both.

Why it exists on the server too: in WebRTC mode the server already holds
every frame as decoded pixels (it needs them for the model) and is the one
writing the recording. Deciding in/out here means one process decides and
acts, no browser round trip, and inference can be skipped while the scope is
confirmed outside the body.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

SMALL = 96
DARK_V = 12
SAT_MIN = 40
BRIGHT_MIN = 50
VALID_FLOOR = 12

MU = (100.0, 0.550, 0.300)
SIGMA = (7.8, 0.200, 0.120)
W = (4.0, 3.0, 1.0)
B0 = 0.0

SPREAD_REF = 20.0
SPREAD_SIGMA = 8.0
SPREAD_W = 2.0

MOTION_REF_LOG10 = -5.7
MOTION_SIGMA_LOG10 = 1.0
MOTION_W = 2.0
MOTION_WINDOW = 12
MOTION_TRIM = 1

ENTER = 0.70
EXIT = 0.30
DWELL_OUT = 2
DWELL_IN = 2
EMA = 0.4

# The browser called its gate every 100 ms and measured every 2nd call, so one
# evaluation per 200 ms. The motion window (12 evaluations) and the dwell are
# counted in evaluations, so the server keeps the same spacing to keep the
# same timing.
EVAL_INTERVAL_S = 0.2


@dataclass
class Features:
    redness: float
    hueRedFrac: float
    satMean: float
    hueSpread: float
    vMean: float
    validFrac: float

    def as_dict(self) -> dict:
        return {k: round(float(v), 5) for k, v in self.__dict__.items()}


def thumbnail(bgr: np.ndarray) -> np.ndarray:
    """96x96 RGB uint8, area-averaged (the browser's canvas shrink is smooth too)."""
    import cv2
    small = cv2.resize(bgr, (SMALL, SMALL), interpolation=cv2.INTER_AREA)
    return small[:, :, ::-1]


def features_rgb(rgb: np.ndarray) -> Features:
    """Colour statistics over a small RGB uint8 image. Same arithmetic as
    inBody.ts features(), vectorised."""
    px = rgb.reshape(-1, 3).astype(np.int32)
    total = px.shape[0]
    r, g, b = px[:, 0], px[:, 1], px[:, 2]
    v = px.max(axis=1)
    keep = v > DARK_V
    n = int(keep.sum())
    if n == 0 or n < 0.05 * total:
        return Features(0.0, 0.0, 0.0, 180.0, 0.0, n / total)

    r, g, b, v = r[keep], g[keep], b[keep], v[keep]
    mn = np.minimum(np.minimum(r, g), b)
    s = (v - mn) * 255.0 / v

    valid = (r >= VALID_FLOOR) & (g >= VALID_FLOOR) & (b >= VALID_FLOOR)
    if valid.any():
        rv, gv, bv = r[valid], g[valid], b[valid]
        redness = float(np.floor(255 * rv / (rv + gv + bv)).mean())
    else:
        redness = 0.0

    sat = s > SAT_MIN
    sat_n = int(sat.sum())
    hue_red_frac = 0.0
    hue_spread = 0.0
    if sat_n > 0:
        rs, gs, bs, vs = (x[sat].astype(np.float64) for x in (r, g, b, v))
        c = vs - mn[sat]
        h = np.zeros_like(vs)
        nz = c != 0
        is_r = nz & (vs == rs)
        is_g = nz & ~is_r & (vs == gs)
        is_b = nz & ~is_r & ~is_g
        # JS % keeps the dividend's sign; np.fmod does the same.
        h[is_r] = 30 * np.fmod((gs[is_r] - bs[is_r]) / c[is_r], 6)
        h[is_g] = 30 * ((bs[is_g] - rs[is_g]) / c[is_g] + 2)
        h[is_b] = 30 * ((rs[is_b] - gs[is_b]) / c[is_b] + 4)
        h[h < 0] += 180
        hue_red_frac = float(((h <= 20) | (h >= 160)).sum()) / sat_n
        if sat_n > 10:
            a = h * (math.pi / 90)
            R = min(1.0, math.hypot(float(np.cos(a).mean()), float(np.sin(a).mean())))
            hue_spread = (180 / math.pi) * math.sqrt(-2 * math.log(max(R, 1e-9)))

    return Features(
        redness=redness,
        hueRedFrac=hue_red_frac,
        satMean=float(s.sum()) / n / 255,
        hueSpread=hue_spread,
        vMean=float(v.sum()) / n / 255,
        validFrac=n / total,
    )


def _sigmoid(z: float) -> float:
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


def p_in_body(f: Features, motion: float | None = None) -> float:
    if f.vMean * 255 < BRIGHT_MIN:
        return 0.0
    x = (f.redness, f.hueRedFrac, f.satMean)
    z = B0 + sum(W[i] * ((x[i] - MU[i]) / SIGMA[i]) for i in range(3))
    z += SPREAD_W * ((SPREAD_REF - f.hueSpread) / SPREAD_SIGMA)
    if motion is not None and motion > 0:
        z += min(0.0, MOTION_W * ((math.log10(motion) - MOTION_REF_LOG10) / MOTION_SIGMA_LOG10))
    return _sigmoid(z)


class InBodyGate:
    """Same state machine as inBody.ts's InBodyGate, minus EVAL_EVERY: the
    caller decides when to evaluate (every EVAL_INTERVAL_S)."""

    def __init__(self) -> None:
        self.reset()

    def reset(self, start_inside: bool = True) -> None:
        self.inside = start_inside
        self.p = 1.0 if start_inside else 0.0
        self.motion: float | None = None
        self.features: Features | None = None
        self._streak = 0
        self._cold = True
        self._history: list[float] = []

    def _update_motion(self, redness: float) -> float | None:
        self._history.append(redness)
        if len(self._history) > MOTION_WINDOW:
            self._history.pop(0)
        if len(self._history) < MOTION_WINDOW:
            return None
        d = sorted(abs(self._history[i] - self._history[i - 1]) for i in range(1, len(self._history)))
        kept = d[MOTION_TRIM:len(d) - MOTION_TRIM] if len(d) > 2 * MOTION_TRIM + 1 else d
        if len(kept) < 2 or kept[-1] == 0:
            return None
        mean = sum(kept) / len(kept)
        return sum((x - mean) ** 2 for x in kept) / len(kept)

    def update_features(self, f: Features) -> bool:
        """One evaluation. Returns the (debounced) verdict: True = inside."""
        self.features = f
        self.motion = self._update_motion(f.redness)
        raw = p_in_body(f, self.motion)
        self.p = EMA * raw + (1 - EMA) * self.p
        if self._cold:
            self._cold = False
            self.inside = raw > EXIT
            self._streak = 0
            return self.inside
        want = (not raw < EXIT) if self.inside else raw > ENTER
        if want != self.inside:
            needed = DWELL_IN if want else DWELL_OUT
            self._streak += 1
            if self._streak >= needed:
                self.inside = want
                self._streak = 0
        else:
            self._streak = 0
        return self.inside

    def update(self, bgr: np.ndarray) -> bool:
        return self.update_features(features_rgb(thumbnail(bgr)))
