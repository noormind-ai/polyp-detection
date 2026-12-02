"""Auto-record rules for WebRTC mode, decided on the server.

Pure state machine, no I/O: fed the in-body gate's verdict and the clock, it
says what the recording should be doing. backend/routes/webrtc_infer.py
applies the answer to the real recording. Unit-tested with plain numbers in
backend/tests/test_auto_record.py.

Three timescales, all counted from the moment the gate first called "out":

  < PAUSE_CONFIRM_S    nothing changes. A gate flicker, or the scope
                       brushing the anus, must not pause the video or blind
                       the AI. This is the "only when we're sure" rule.
  >= PAUSE_CONFIRM_S   CONFIRMED out: recording pauses (same file, ready to
                       resume) and the server stops running the model.
  >= stop_ms           the procedure is over: recording is finalized, and
                       the browser is told so it can rotate the case id.
                       The next entry opens a new recording.

Going back in at any point clears all of it at once: inference resumes
immediately and the same recording resumes (or a new one starts, after a
stop).
"""
from __future__ import annotations

from dataclasses import dataclass

# How long "out of body" must hold, unbroken, before we treat it as real.
# The gate itself flips after ~0.4 s (2 evaluations); clinic sessions showed it
# bouncing in and out within a second or two, which used to pause the video
# for a fraction of a second each time. 5 s is far longer than any bounce seen
# and far shorter than a real withdrawal between segments.
PAUSE_CONFIRM_S = 5.0

# Same bounds and default as the browser's slider (useSessionRecorder.ts).
DEFAULT_STOP_S = 60.0
MIN_STOP_S = 15.0
MAX_STOP_S = 600.0


@dataclass
class Settings:
    """What the browser tells us. Re-sent whenever it changes."""
    # Auto-record allowed at all: the "Save video" switch, AND a live source
    # (a replayed file is never auto-recorded -- see LiveCameraPlayer).
    enabled: bool = False
    # The in-body filter switch. Off = every frame counts as inside, as before.
    filter: bool = True
    stop_s: float = DEFAULT_STOP_S
    case_id: str = ""
    source: str = "camera"
    # The browser rotates the case id after an out-of-body stop (kiosk). If
    # so, don't start the next recording until the new id has arrived, or it
    # would be filed under the patient who just left.
    rotates_case: bool = False

    @classmethod
    def from_msg(cls, msg: dict) -> "Settings":
        try:
            stop_s = float(msg.get("stop_ms", DEFAULT_STOP_S * 1000)) / 1000
        except (TypeError, ValueError):
            stop_s = DEFAULT_STOP_S
        if not (MIN_STOP_S <= stop_s <= MAX_STOP_S):
            stop_s = DEFAULT_STOP_S
        source = msg.get("source") if msg.get("source") in ("camera", "screen") else "camera"
        return cls(enabled=bool(msg.get("enabled")), filter=msg.get("filter") is not False,
                   stop_s=stop_s, case_id=str(msg.get("case_id") or "")[:64], source=source,
                   rotates_case=bool(msg.get("rotates_case")))


class AutoRecord:
    """step() returns one of: "start" (open a new recording, or resume the
    paused one), "pause", "stop", or None (leave it as it is). The caller
    passes the recording's real state, so a manual stop or a failed start is
    never fought."""

    def __init__(self) -> None:
        self.settings = Settings()
        self.out_since: float | None = None
        self._stopped_this_exit = False
        # Case id an auto-stop happened under, while waiting for a new one.
        self._ended_case: str | None = None

    def configure(self, s: Settings) -> None:
        if not s.filter and self.settings.filter:
            self.out_since = None
            self._stopped_this_exit = False
        if self._ended_case is not None and (s.case_id != self._ended_case or not s.rotates_case):
            self._ended_case = None
        self.settings = s

    def confirmed_out(self, now: float) -> bool:
        return (self.settings.filter and self.out_since is not None
                and now - self.out_since >= PAUSE_CONFIRM_S)

    def note(self, inside: bool, now: float) -> None:
        """Feed one gate verdict."""
        if not self.settings.filter:
            inside = True
        if inside:
            self.out_since = None
            self._stopped_this_exit = False
        elif self.out_since is None:
            self.out_since = now

    def step(self, rec_state: str, now: float) -> str | None:
        """rec_state: "none" (no open recording), "recording" or "paused"."""
        if not self.settings.enabled:
            return None
        out_for = None if self.out_since is None else now - self.out_since

        if out_for is not None and out_for >= self.settings.stop_s and not self._stopped_this_exit:
            self._stopped_this_exit = True
            if rec_state != "none":
                if self.settings.rotates_case:
                    self._ended_case = self.settings.case_id
                return "stop"
            return None

        if self.confirmed_out(now):
            return "pause" if rec_state == "recording" else None

        # Out but not yet sure: leave a running recording running -- and do
        # NOT open a new one. Starting needs a real "inside", or a session
        # that begins with the scope still on the trolley would record the
        # room for PAUSE_CONFIRM_S.
        if out_for is not None:
            return None
        if rec_state == "paused":
            return "start"
        if rec_state == "none":
            if self._ended_case is not None or not self.settings.case_id:
                return None  # waiting for the browser's new case id
            return "start"
        return None
