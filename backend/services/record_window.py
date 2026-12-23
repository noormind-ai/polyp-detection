"""When the server may START saving a procedure video.

The clinic only wants videos from its colonoscopy list: Sunday to Wednesday,
12:45-16:00, Tehran time. Anything else (evening tests, weekend demos) is not
saved. Checked once, when a recording is opened (recordings.open_recording,
shared by the browser upload and the WebRTC recorder). A recording that is
already running when the window closes is left to finish: cutting a procedure
off at 16:00 would lose the part that matters.

Live detection is not affected -- only the saving of the video.

Configured by POLYP_RECORD_WINDOW, e.g. "sun-wed 12:45-16:00" (the default).
Days: sat sun mon tue wed thu fri, a range "sun-wed" or a list "sun,tue".
"always" (or "off") turns the rule off. A value that cannot be parsed falls
back to the default rather than silently allowing everything.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from datetime import datetime, time
from zoneinfo import ZoneInfo

log = logging.getLogger("record_window")

TZ = ZoneInfo("Asia/Tehran")
DEFAULT = "sun-wed 12:45-16:00"
# Python's weekday(): Monday = 0.
_DAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
# Iranian week order, so a range like "sat-wed" walks the right way.
_ORDER = ["sat", "sun", "mon", "tue", "wed", "thu", "fri"]


@dataclass(frozen=True)
class Window:
    days: frozenset[int]
    start: time
    end: time
    text: str

    def allows(self, now: datetime) -> bool:
        local = now.astimezone(TZ)
        return local.weekday() in self.days and self.start <= local.time() < self.end


def _parse_days(spec: str) -> frozenset[int]:
    days: set[int] = set()
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-")
            i, j = _ORDER.index(a), _ORDER.index(b)
            if j < i:
                raise ValueError(part)
            days.update(_DAYS[d] for d in _ORDER[i:j + 1])
        else:
            days.add(_DAYS[part])
    return frozenset(days)


def parse(value: str) -> Window | None:
    """None means no restriction. Raises ValueError on a bad value."""
    value = value.strip().lower()
    if value in ("always", "off", "none"):
        return None
    days, hours = value.split()
    start, end = (time.fromisoformat(h) for h in hours.split("-"))
    if start >= end:
        raise ValueError(value)
    return Window(_parse_days(days), start, end, value)


def from_env() -> Window | None:
    raw = os.environ.get("POLYP_RECORD_WINDOW", "").strip() or DEFAULT
    try:
        return parse(raw)
    except (ValueError, KeyError):
        log.error("POLYP_RECORD_WINDOW=%r is not valid; using %r", raw, DEFAULT)
        return parse(DEFAULT)


WINDOW = from_env()


def refusal(now: datetime | None = None, window: Window | None = WINDOW) -> str | None:
    """A message for the user if saving is not allowed now, else None."""
    if window is None or window.allows(now or datetime.now(TZ)):
        return None
    return ("ضبط ویدیو فقط یکشنبه تا چهارشنبه، ۱۲:۴۵ تا ۱۶:۰۰ مجاز است. "
            f"Video is only saved during clinic hours ({window.text}, Tehran time)."
            if window.text == DEFAULT else
            f"Video is only saved during clinic hours ({window.text}, Tehran time).")
