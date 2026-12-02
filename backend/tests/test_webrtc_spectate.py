"""WebRTC sessions mirror their frames to spectators, like JPEG mode does,
without ever holding up the live loop. Spectator sockets are fakes; the
route and bus code under test are real."""
import asyncio

import numpy as np
import pytest

from backend.routes import infer
from backend.routes import webrtc_infer as w
from backend.services import spectate_bus

BOX = {"bbox": [10, 10, 40, 40], "conf": 0.8}


class FakeSpectator:
    def __init__(self, delay: float = 0.0):
        self.got = []
        self.delay = delay

    async def send_bytes(self, b):
        if self.delay:
            await asyncio.sleep(self.delay)
        self.got.append(b)


def unpack(frame: bytes):
    import json
    n = int.from_bytes(frame[:4], "big")
    return json.loads(frame[4:4 + n]), frame[4 + n:]


@pytest.fixture(autouse=True)
def clean_bus():
    yield
    spectate_bus._subscribers.clear()
    spectate_bus._active_rooms.clear()


def img():
    return np.zeros((240, 320, 3), dtype=np.uint8)


async def drain():
    while w._spectate_tasks:
        await asyncio.gather(*list(w._spectate_tasks))


def test_frame_reaches_spectator_with_boxes_and_jpeg():
    async def run():
        spec = FakeSpectator()
        spectate_bus.subscribe("c1", spec)
        sess = w._Session(None, "u", "c1")
        w._spectate_feed(sess, img(), [BOX], {"modal_ms": 5})
        await drain()
        assert len(spec.got) == 1
        meta, jpeg = unpack(spec.got[0])
        assert meta["boxes"] == [BOX]
        assert meta["timing"] == {"modal_ms": 5}
        assert "sent_at_ms" in meta
        assert jpeg[:2] == b"\xff\xd8"  # JPEG magic
        assert sess.spectate_busy is False
    asyncio.run(run())


def test_large_frame_is_shrunk_and_boxes_follow():
    async def run():
        import cv2
        spec = FakeSpectator()
        spectate_bus.subscribe("c1", spec)
        big = np.zeros((1080, 1344, 3), dtype=np.uint8)
        w._spectate_feed(w._Session(None, "u", "c1"), big, [{"bbox": [0, 0, 1344, 1080], "conf": 0.5}], {})
        await drain()
        meta, jpeg = unpack(spec.got[0])
        pic = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
        assert max(pic.shape[:2]) == w.SPECTATE_MAX_SIDE
        # The picture's size is rounded to whole pixels, the box is not.
        assert meta["boxes"][0]["bbox"] == pytest.approx(
            [0, 0, pic.shape[1], pic.shape[0]], abs=1)
    asyncio.run(run())


def test_nobody_watching_or_no_case_id_does_nothing():
    async def run():
        w._spectate_feed(w._Session(None, "u", "c1"), img(), [BOX], {})
        spectate_bus.subscribe("c1", FakeSpectator())
        w._spectate_feed(w._Session(None, "u", None), img(), [BOX], {})
        assert not w._spectate_tasks
    asyncio.run(run())


def test_slow_spectator_skips_frames_instead_of_queueing():
    async def run():
        spec = FakeSpectator(delay=0.05)
        spectate_bus.subscribe("c1", spec)
        sess = w._Session(None, "u", "c1")
        for _ in range(5):
            w._spectate_feed(sess, img(), [], {})  # returns at once each time
        await drain()
        assert len(spec.got) == 1
    asyncio.run(run())


def test_webrtc_room_is_in_spectator_lobby_but_not_sessions_active():
    async def run():
        spectate_bus.mark_room_active("c1", "cpu", "u", transport="webrtc")
        spectate_bus.mark_room_active("c2", "cpu", "u")
        assert {r["case_id"] for r in spectate_bus.list_active_rooms()} == {"c1", "c2"}
        res = await infer.sessions_active(user="u")
        assert [r["case_id"] for r in res["rooms"]] == ["c2"]
    asyncio.run(run())


def test_old_connection_cleanup_keeps_the_rebuilt_ones_room():
    old = spectate_bus.mark_room_active("c1", "cpu", "u", transport="webrtc")
    new = spectate_bus.mark_room_active("c1", "cpu", "u", transport="webrtc")
    spectate_bus.mark_room_inactive_if_mine("c1", old)
    assert spectate_bus._active_rooms.get("c1") is new
    spectate_bus.mark_room_inactive_if_mine("c1", new)
    assert "c1" not in spectate_bus._active_rooms
