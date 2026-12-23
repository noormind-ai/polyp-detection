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
