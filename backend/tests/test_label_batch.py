"""tools/label_batch.py: crop detection, live-session guard, and an end-to-end
run on a tiny synthetic video with a stand-in model."""
import json
import time

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from tools import label_batch as lb  # noqa: E402


def bordered(w=1920, h=1080, x0=552, x1=1908, color=(60, 90, 200)):
    """A frame like our clinic recordings: black column on the left, thin one
    on the right, reddish picture in between."""
    img = np.zeros((h, w, 3), np.uint8)
    img[:, x0:x1] = color
    return img


def test_fov_rect_finds_picture_area():
    x, y, w, h = lb.fov_rect(bordered())
    # Rounded outwards at the 160px probe scale (12 px per probe column).
    assert 540 <= x <= 552 and 1908 <= x + w <= 1920
    assert (y, h) == (0, 1080)


def test_fov_rect_rejects_dark_frame():
    assert lb.fov_rect(np.zeros((1080, 1920, 3), np.uint8)) is None


def test_fov_rect_ignores_green_padding_band():
    img = bordered()
    img[900:, :] = (0, 120, 0)  # unwritten-buffer green across the bottom
    x, y, w, h = lb.fov_rect(img)
    assert x >= 540 and y + h <= 912


def test_median_rect_ignores_outliers():
    good = (552, 0, 1356, 1080)
    rects = [good] * 7 + [(0, 0, 1920, 1080), (612, 132, 1284, 948)]
    assert lb.median_rect(rects) == good
    assert lb.median_rect([]) is None


def write_meta(d, status, updated_at):
    d.mkdir(parents=True, exist_ok=True)
    (d / "r.json").write_text(json.dumps({"status": status, "updated_at": updated_at}))


def test_live_guard(tmp_path):
    now = 1_000_000.0
    write_meta(tmp_path / "recordings" / "a", "complete", now)
    assert not lb.live_recording_active(tmp_path, now)
    write_meta(tmp_path / "recordings" / "b", "recording", now - 500)  # died long ago
    assert not lb.live_recording_active(tmp_path, now)
    write_meta(tmp_path / "recordings" / "c", "recording", now - 10)
    assert lb.live_recording_active(tmp_path, now)


def test_fit_for_model_matches_live_route():
    small, k = lb.fit_for_model(np.zeros((1080, 1356, 3), np.uint8), 320)
    assert max(small.shape[:2]) == 320 and k == pytest.approx(1356 / small.shape[1])
    same, k1 = lb.fit_for_model(np.zeros((200, 300, 3), np.uint8), 320)
    assert same.shape == (200, 300, 3) and k1 == 1.0


class FakeModel:
    """Stands in for lb.Model: one box per frame at a fixed place."""
    imgsz = 320

    def input_tensor(self, crop):
        small, k = lb.fit_for_model(crop, self.imgsz)
        x = cv2.resize(small, (320, 320))[:, :, ::-1].transpose(2, 0, 1)[None] / 255.0
        return x.astype(np.float32), small, k

    def predict(self, crop):
        self.shapes = getattr(self, "shapes", set()) | {crop.shape}
        return [[10.0, 20.0, 110.0, 120.0, 0.42]]


def make_video(path, n=30, w=640, h=360):
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 15, (w, h))
    for i in range(n):
        f = np.zeros((h, w, 3), np.uint8)
        f[:, 184:636] = (60, 90 + i, 200)
        vw.write(f)
    vw.release()


def test_run_one_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setattr(lb, "FOV_SAMPLES", 5)
    video = tmp_path / "v.mp4"
    make_video(video)
    out = tmp_path / "out"
    model = FakeModel()
    lb.run_one(video, out, model, guard=lambda: False)

    prog = json.loads((out / "progress.json").read_text())
    assert prog["status"] == "done" and prog["frame"] == 30

    fov = json.loads((out / "fov.json").read_text())
    assert fov["rect"]["x"] >= 176 and fov["rect"]["x"] + fov["rect"]["w"] >= 632
    # The model only ever saw the cropped picture, never the black column.
    assert model.shapes == {(360, fov["rect"]["w"], 3)}

    lines = [json.loads(l) for l in (out / "detections.jsonl").read_text().splitlines()]
    assert [l["i"] for l in lines] == list(range(30))
    assert lines[0]["boxes"] == [[10.0, 20.0, 110.0, 120.0, 0.42]]
    assert all(lines[k]["t_ms"] <= lines[k + 1]["t_ms"] for k in range(29))

    assert len(list((out / "frames").glob("*.jpg"))) == 30
    assert len(list((out / "preview").glob("input_*.png"))) == 12
    assert list((out / "preview").glob("sample_*.jpg"))


def test_run_one_waits_while_live(tmp_path, monkeypatch):
    monkeypatch.setattr(lb, "FOV_SAMPLES", 3)
    monkeypatch.setattr(lb, "PAUSE_SLEEP_S", 0.01)
    video = tmp_path / "v.mp4"
    make_video(video, n=5)
    calls = iter([True, True, False] + [False] * 100)
    seen = []

    def guard():
        busy = next(calls)
        if busy:
            seen.append(json.loads((tmp_path / "o" / "progress.json").read_text())["status"])
        return busy

    lb.run_one(video, tmp_path / "o", FakeModel(), guard=guard)
    assert json.loads((tmp_path / "o" / "progress.json").read_text())["status"] == "done"
    assert seen and seen[-1] == "paused"
