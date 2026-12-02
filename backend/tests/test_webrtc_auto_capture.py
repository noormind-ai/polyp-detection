"""The WebRTC route decides auto-capture on the server: frames with boxes in,
files and "captured" messages out. Socket and disk are fakes; the route code
under test is real."""
import asyncio
import json
import threading
import types

import numpy as np
import pytest

from backend.routes import webrtc_infer as w

BOX = {"bbox": [10, 10, 40, 40], "conf": 0.8}


class FakeWS:
    def __init__(self):
        self.out = []

    async def send_text(self, s):
        self.out.append(json.loads(s))


@pytest.fixture
def saved(monkeypatch):
    """Records each _save_and_record call and the thread it ran on."""
    from backend.routes import feedback
    calls = []

    def fake_save(case_id, image, video, extra):
        calls.append({"case_id": case_id, "extra": extra, "thread": threading.get_ident()})
        return f"f{len(calls)}.jpg"
    monkeypatch.setattr(feedback, "_save_and_record", fake_save)
    return calls


def settings(**kw):
    return {"type": "capture_settings", "enabled": True, "case_id": "c1", **kw}


async def drain(sess):
    """Let the worker take everything queued, then wait for its filings."""
    while not sess.capture_q.empty():
        await asyncio.sleep(0.01)
    await asyncio.sleep(0.05)
    if sess.capture_tasks:
        await asyncio.gather(*list(sess.capture_tasks))


def frame(sess, t, boxes):
    img = np.zeros((90, 120, 3), np.uint8)
    fid = sess.remember(img)
    w._capture_feed(sess, boxes, img, fid, t)


def test_server_files_first_and_best_off_the_event_loop(saved):
    async def go():
        sess = w._Session(FakeWS(), "tester")
        await w._handle_control(sess, settings())
        loop_thread = threading.get_ident()
        frame(sess, 0.0, [BOX])
        frame(sess, 0.5, [BOX])
        frame(sess, 1.0, [BOX])
        await drain(sess)
        sess.capture_worker.cancel()
        return sess, loop_thread
    sess, loop_thread = asyncio.run(go())

    assert [c["extra"]["capture_kind"] for c in saved] == ["first", "best"]
    assert all(c["case_id"] == "c1" for c in saved)
    assert all(c["thread"] != loop_thread for c in saved)  # encode+save in a worker thread
    assert sess.websocket.out[0] == {"type": "capture_mode", "server": True}
    caps = [m for m in sess.websocket.out if m.get("type") == "captured"]
    assert [m["kind"] for m in caps] == ["first", "best"]
    # Boxes and image are the same frame, the same size.
    assert caps[0]["auto"] is True and caps[0]["width"] == 120 and caps[0]["height"] == 90
    assert caps[0]["boxes"] == [BOX]


class FakeFrame:
    def to_ndarray(self, format):
        return np.zeros((90, 120, 3), np.uint8)


class FakeTrack:
    """Delivers `n` frames, one per recv(), then ends."""
    def __init__(self, n):
        self.n = n

    async def recv(self):
        if self.n <= 0:
            await asyncio.sleep(3600)
        self.n -= 1
        await asyncio.sleep(0.01)
        return FakeFrame()


class FakeEngine:
    name = "fake"

    async def infer_array(self, img):
        return [dict(BOX)], {"modal_ms": 1}


def test_real_frame_loop_sends_boxes_before_any_capture_work(saved, monkeypatch):
    """The live overlay's latency must not include auto-capture: every
    result message for a frame goes out before that frame is filed."""
    # The route's clock only -- patching time.monotonic itself would also
    # move asyncio's own timers.
    clock = iter(i * 0.3 for i in range(1000))
    monkeypatch.setattr(w, "time", types.SimpleNamespace(monotonic=lambda: next(clock)))
    order = []
    real_feed = w._capture_feed

    def spy_feed(sess, detections, img, frame_id, now):
        order.append(("feed", frame_id))
        real_feed(sess, detections, img, frame_id, now)
    monkeypatch.setattr(w, "_capture_feed", spy_feed)

    async def go():
        ws = FakeWS()
        sess = w._Session(ws, "tester")
        orig_send = sess.send

        async def spy_send(payload):
            if "boxes" in payload and payload.get("type") is None:
                order.append(("boxes", payload["frame"]))
            await orig_send(payload)
        sess.send = spy_send
        w._handle_auto(sess, {"type": "auto", "enabled": False, "filter": False})
        await w._handle_control(sess, settings())
        task = asyncio.create_task(w._consume_track(FakeTrack(6), sess, FakeEngine()))
        await asyncio.sleep(0.5)
        await drain(sess)
        task.cancel()
        sess.capture_worker.cancel()
        return sess
    sess = asyncio.run(go())

    frames = [f for k, f in order if k == "boxes"]
    assert frames, "no frames inferred"
    for f in frames:
        assert order.index(("boxes", f)) < order.index(("feed", f))
    kinds = [c["extra"]["capture_kind"] for c in saved]
    assert kinds[:2] == ["first", "best"]


def test_page_without_settings_keeps_the_old_path(saved):
    async def go():
        sess = w._Session(FakeWS(), "tester")
        frame(sess, 0.0, [BOX])
        await asyncio.sleep(0.05)
        assert sess.capture_q is None
        fid = sess.frame_no
        await w._handle_control(sess, {"type": "capture", "ref": "c1", "frame": fid,
                                       "kind": "first", "boxes": [BOX], "case_id": "c9"})
        return sess
    sess = asyncio.run(go())
    assert [c["case_id"] for c in saved] == ["c9"]
    assert sess.websocket.out[-1]["ref"] == "c1"


def test_outside_frames_are_never_filed(saved):
    async def go():
        sess = w._Session(FakeWS(), "tester")
        await w._handle_control(sess, settings())
        sess.inside = False
        frame(sess, 0.0, [BOX])
        frame(sess, 1.0, [BOX])
        await drain(sess)
        sess.capture_worker.cancel()
    asyncio.run(go())
    assert saved == []


def test_procedure_not_started_files_nothing(saved):
    async def go():
        sess = w._Session(FakeWS(), "tester")
        await w._handle_control(sess, settings(enabled=False))
        frame(sess, 0.0, [BOX])
        await drain(sess)
        sess.capture_worker.cancel()
    asyncio.run(go())
    assert saved == []


def test_frame_queued_before_a_case_change_is_dropped(saved):
    async def go():
        sess = w._Session(FakeWS(), "tester")
        await w._handle_control(sess, settings())
        frame(sess, 0.0, [BOX])          # queued under c1...
        await w._handle_control(sess, settings(case_id="c2"))  # ...before the worker runs
        await drain(sess)
        frame(sess, 5.0, [BOX])
        await drain(sess)
        sess.capture_worker.cancel()
    asyncio.run(go())
    assert [c["case_id"] for c in saved] == ["c2"]
