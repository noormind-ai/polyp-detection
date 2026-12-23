"""Read-only labeling API over what tools/label_batch.py writes."""
import json

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.routes.auth import current_user


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("POLYP_LABELING_DIR", str(tmp_path))
    monkeypatch.delenv("POLYP_LABELING_USERS", raising=False)   # default: fati
    who = {"u": "fati"}
    app.dependency_overrides[current_user] = lambda: who["u"]
    rd = tmp_path / "batch1" / "rec1"
    (rd / "preview").mkdir(parents=True)
    (rd / "frames").mkdir()
    (tmp_path / "batch1" / "batch.json").write_text(json.dumps({
        "batch": "batch1", "created_at": 1, "model": "rtdetr",
        "recordings": [{"case_id": "c1", "recording_id": "rec1", "path": "x"},
                       {"case_id": "c2", "recording_id": "rec2", "path": "y"}]}))
    (rd / "progress.json").write_text(json.dumps({"status": "done", "frame": 2, "total": 2}))
    (rd / "fov.json").write_text(json.dumps({"rect": {"x": 552, "y": 0, "w": 1356, "h": 1080},
                                              "trimmed_fraction": 0.29, "samples": [1, 2]}))
    (rd / "preview" / "input_0000.png").write_bytes(b"png")
    (rd / "frames" / "000001.jpg").write_bytes(b"jpg")
    (rd / "detections.jsonl").write_text(
        '{"i": 0, "t_ms": 0.0, "boxes": []}\n'
        '{"i": 1, "t_ms": 70.0, "boxes": [[1, 2, 3, 4, 0.2], [1, 2, 3, 4, 0.6]]}\n')
    c = TestClient(app)
    c.who = who
    yield c
    app.dependency_overrides.clear()


def test_lists_batch_with_progress_and_previews(client):
    [b] = client.get("/api/labeling/batches").json()
    r1, r2 = b["recordings"]
    assert r1["progress"]["status"] == "done"
    assert r1["fov"]["rect"]["x"] == 552 and "samples" not in r1["fov"]
    assert r1["previews"] == ["input_0000.png"]
    assert r2["progress"] == {"status": "queued"} and r2["previews"] == []


def test_serves_preview_frame_and_scores(client):
    assert client.get("/api/labeling/batch1/rec1/preview/input_0000.png").content == b"png"
    assert client.get("/api/labeling/batch1/rec1/frame/1").content == b"jpg"
    assert client.get("/api/labeling/batch1/rec1/frame/5").status_code == 404
    assert client.get("/api/labeling/batch1/rec1/scores").json() == {"t_ms": [0.0, 70.0], "top": [0.0, 0.6]}


def test_only_allowed_accounts(client, monkeypatch):
    client.who["u"] = "masoud.clinic"
    assert client.get("/api/labeling/batches").status_code == 403
    monkeypatch.setenv("POLYP_LABELING_USERS", "fati,masoud.clinic")
    assert client.get("/api/labeling/batches").status_code == 200
    client.who["u"] = None
    assert client.get("/api/labeling/batches").status_code == 401


def test_rejects_path_tricks(client):
    for url in ("/api/labeling/batch1/rec1/preview/..%2Fprogress.json",
                "/api/labeling/batch1/rec1/preview/.hidden",
                "/api/labeling/..%2F..%2Fetc/rec1/scores"):
        assert client.get(url).status_code in (400, 404)


def test_detections_include_every_box_and_the_crop(client):
    d = client.get("/api/labeling/batch1/rec1/detections").json()
    assert d["t_ms"] == [0.0, 70.0]
    assert d["boxes"] == [[], [[1, 2, 3, 4, 0.2], [1, 2, 3, 4, 0.6]]]
    assert d["rect"]["x"] == 552


def test_labels_round_trip(client, tmp_path):
    assert client.get("/api/labeling/batch1/rec1/labels").json() == {"polyps": []}
    r = client.put("/api/labeling/batch1/rec1/labels", json={"polyps": [{"id": "p1", "status": "fp"}]})
    assert r.status_code == 200
    got = client.get("/api/labeling/batch1/rec1/labels").json()
    assert got["polyps"] == [{"id": "p1", "status": "fp"}] and got["updated_by"] == "fati"
    assert not (tmp_path / "batch1" / "rec1" / "labels.json.tmp").exists()
    assert client.put("/api/labeling/batch1/rec1/labels", json={"x": 1}).status_code == 400
    client.who["u"] = "masoud.clinic"
    assert client.put("/api/labeling/batch1/rec1/labels", json={"polyps": []}).status_code == 403


def test_propagate_follows_a_moving_blob_back(client, tmp_path):
    """A textured square drifting right 3 px per frame: tracking back from the
    last frame must walk it left, in cropped full-res coordinates."""
    import cv2
    import numpy as np
    rd = tmp_path / "batch1" / "rec1"
    (rd / "fov.json").write_text(json.dumps({"rect": {"x": 0, "y": 0, "w": 400, "h": 300},
                                              "frame_scale": 0.5}))
    rng = np.random.default_rng(0)
    patch = (rng.random((40, 40)) * 255).astype(np.uint8)
    bg = cv2.GaussianBlur((rng.random((150, 200)) * 60).astype(np.uint8), (0, 0), 3)
    for i in range(10):          # frames are 200x150 = crop (400x300) * scale 0.5
        img = bg.copy()
        x = 40 + 3 * i
        img[50:90, x:x + 40] = patch
        cv2.imwrite(str(rd / "frames" / f"{i:06d}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
    # Seed on frame 9 at full-res coords: (40+27)*2 = 134 .. 214, y 100 .. 180
    r = client.post("/api/labeling/batch1/rec1/propagate",
                    json={"frame": 9, "box": [134, 100, 214, 180], "direction": -1})
    assert r.status_code == 200, r.text
    out = r.json()
    assert [t["i"] for t in out["track"]] == list(range(8, -1, -1))
    assert out["stopped"] == "video edge"
    x1 = out["track"][-1]["box"][0]          # frame 0: expected 80
    assert abs(x1 - 80) < 6, x1


def test_tracker_survives_fast_jumps_and_stops_when_gone(tmp_path):
    """The scope can move tens of px per frame; optical flow alone lost the
    box after one frame on real footage. A blob jumping 30 px per frame must
    still be followed, and the run must end where the blob disappears."""
    import cv2
    import numpy as np
    from backend.services import backtrack
    rng = np.random.default_rng(1)
    patch = (rng.random((40, 40)) * 255).astype(np.uint8)
    patch = cv2.GaussianBlur(patch, (0, 0), 1.2)
    paths = []
    for k in range(8):            # walk order: blob at x = 250 - 30k; gone from k = 6
        img = np.full((200, 400), 90, np.uint8)
        img += (rng.random((200, 400)) * 8).astype(np.uint8)
        if k < 6:
            x = 250 - 30 * k
            img[80:120, x:x + 40] = patch
        p = tmp_path / f"{k}.jpg"
        cv2.imwrite(str(p), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
        paths.append(str(p))
    out, stopped = backtrack.track(paths, [250, 80, 290, 120], 50)
    assert [o["offset"] for o in out] == [1, 2, 3, 4, 5], out
    assert stopped in ("lost", "video edge")
    assert abs(out[-1]["box"][0] - 100) < 5
    assert all(o["how"] != "hold" for o in out)
