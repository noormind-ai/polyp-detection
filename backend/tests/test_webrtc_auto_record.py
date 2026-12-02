"""The WebRTC route applies auto-record on the server: scripted in/out
verdicts in, recording commands and browser messages out. The recorder and
the socket are fakes; the route code under test is real."""
import asyncio
import json

import pytest

from backend.routes import webrtc_infer as w
from backend.services import webrtc_recorder
from backend.services.auto_record import PAUSE_CONFIRM_S


class FakeRec:
    made = []

    def __init__(self, case_id, user, source, size=None):
        self.case_id, self.paused, self.stopped, self.offset_ms = case_id, False, False, 0
        self.id = f"r{len(FakeRec.made) + 1}"
        self.log = []
        FakeRec.made.append(self)

    def start(self):
        self.log.append("start")

    def pause(self):
        self.paused = True
        self.log.append("pause")

    def resume(self):
        if self.paused:
            self.paused = False
            self.log.append("resume")

    def stop(self, reason):
        self.stopped = True
        self.log.append(f"stop:{reason}")


class FakeWS:
    def __init__(self):
        self.out = []

    async def send_text(self, s):
        self.out.append(json.loads(s))


@pytest.fixture
def sess(monkeypatch):
    FakeRec.made = []
    monkeypatch.setattr(webrtc_recorder, "ServerRecording", FakeRec)
    s = w._Session(FakeWS(), "tester")
    w._handle_auto(s, {"type": "auto", "enabled": True, "filter": True, "stop_ms": 60000,
                       "case_id": "c1", "source": "camera", "rotates_case": True})
    return s


def run(sess, script):
    """script: list of (time_s, inside). Feeds the gate verdicts directly."""
    async def go():
        for t, inside in script:
            sess.gate.update = lambda img, v=inside: v
            await w._gate_step(sess, None, t)
            # An auto-stop runs as a background task (it flushes the file):
            # let it finish before the next verdict, as real time would.
            others = [x for x in asyncio.all_tasks() if x is not asyncio.current_task()]
            if others:
                await asyncio.gather(*others)
    asyncio.run(go())


def test_one_patient_one_video_with_brief_and_longer_exits(sess):
    run(sess, [
        (0.0, False), (2.0, False),           # outside at the start: nothing
        (3.0, True),                          # enters: start
        (10.0, False), (12.0, False),         # 2 s out: still recording
        (13.0, True),
        (20.0, False), (20.0 + PAUSE_CONFIRM_S, False),  # surely out: pause
        (40.0, True),                         # back in: same file resumes
    ])
    assert len(FakeRec.made) == 1
    assert FakeRec.made[0].log == ["start", "pause", "resume"]
    assert FakeRec.made[0].case_id == "c1"


def test_long_exit_ends_the_case_and_waits_for_a_new_id(sess):
    run(sess, [(0.0, True), (10.0, False), (16.0, False), (71.0, False)])
    first = FakeRec.made[0]
    assert first.log == ["start", "pause", "stop:out-of-body"]
    done = [m for m in sess.websocket.out if m.get("state") == "complete"]
    assert done and done[0]["case_end"] is True
    run(sess, [(100.0, True)])
    assert len(FakeRec.made) == 1             # old case id: not reused
    w._handle_auto(sess, {"type": "auto", "enabled": True, "case_id": "c2", "rotates_case": True})
    run(sess, [(101.0, True)])
    assert len(FakeRec.made) == 2 and FakeRec.made[1].case_id == "c2"


def test_confirmed_out_is_reported_so_the_browser_drops_boxes(sess):
    run(sess, [(0.0, True), (1.0, False), (1.0 + PAUSE_CONFIRM_S, False)])
    msgs = [m for m in sess.websocket.out if m.get("type") == "inbody"]
    assert msgs[-1]["inside"] is False and msgs[-1]["confirmed_out"] is True
    assert sess.auto.confirmed_out(1.0 + PAUSE_CONFIRM_S)


def test_no_settings_no_recording(monkeypatch):
    FakeRec.made = []
    monkeypatch.setattr(webrtc_recorder, "ServerRecording", FakeRec)
    s = w._Session(FakeWS(), "tester")
    run(s, [(0.0, True), (1.0, True)])
    assert FakeRec.made == []
