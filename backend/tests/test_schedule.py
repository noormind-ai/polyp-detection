"""Tests for the clinic-hours schedule API.

Run from the repo root:  python -m pytest backend/tests -q
"""
import pytest
from fastapi.testclient import TestClient

from backend import db
from backend.main import app
from backend.routes.auth import current_user


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("POLYP_FEEDBACK_DB", str(tmp_path / "t.db"))
    db.init()
    who = {"u": "dr_a"}
    app.dependency_overrides[current_user] = lambda: who["u"]
    c = TestClient(app)
    c.who = who
    yield c
    app.dependency_overrides.clear()


def slot(wd, a, b):
    return {"weekday": wd, "start": a, "end": b}


def test_routine_roundtrip_and_replace(client):
    r = client.put("/api/schedule/routine", json={"slots": [slot(0, "13:00", "15:00"), slot(2, "09:00", "12:00")]})
    assert r.status_code == 200
    assert len(client.get("/api/schedule/routine").json()["slots"]) == 2
    client.put("/api/schedule/routine", json={"slots": [slot(0, "10:00", "11:00")]})
    assert client.get("/api/schedule/routine").json()["slots"] == [slot(0, "10:00", "11:00")]


def test_rejects_bad_times_and_overlap(client):
    for bad in ([slot(0, "15:00", "13:00")], [slot(0, "9", "10")],
                [slot(0, "09:00", "12:00"), slot(0, "11:00", "13:00")]):
        assert client.put("/api/schedule/routine", json={"slots": bad}).status_code == 422


def test_week_uses_routine_then_exception_override(client):
    client.put("/api/schedule/routine", json={"slots": [slot(0, "13:00", "15:00")]})
    # 2026-12-14 is a Monday
    days = client.get("/api/schedule/week", params={"start": "2026-12-14"}).json()["days"]
    assert days[0]["source"] == "routine" and days[0]["slots"] == [{"start": "13:00", "end": "15:00"}]
    assert days[1]["slots"] == []
    # cancel that Monday, and add hours on a Tuesday
    client.put("/api/schedule/exceptions/2026-12-14", json={"slots": [], "note": "conference"})
    client.put("/api/schedule/exceptions/2026-12-15", json={"slots": [{"start": "08:00", "end": "10:00"}]})
    days = client.get("/api/schedule/week", params={"start": "2026-12-14"}).json()["days"]
    assert days[0]["source"] == "exception" and days[0]["slots"] == [] and days[0]["note"] == "conference"
    assert days[1]["slots"] == [{"start": "08:00", "end": "10:00"}]
    # reverting brings the routine back
    client.delete("/api/schedule/exceptions/2026-12-14")
    days = client.get("/api/schedule/week", params={"start": "2026-12-14"}).json()["days"]
    assert days[0]["source"] == "routine" and len(days[0]["slots"]) == 1


def test_week_accepts_a_longer_range_and_caps_it(client):
    client.put("/api/schedule/exceptions/2026-12-10", json={"slots": [], "note": "trip"})
    days = client.get("/api/schedule/week", params={"start": "2026-12-02", "days": 16}).json()["days"]
    assert len(days) == 16 and days[-1]["date"] == "2026-12-17"
    assert [d["date"] for d in days if d["source"] == "exception"] == ["2026-12-10"]
    assert client.get("/api/schedule/week", params={"start": "2026-12-02", "days": 5000}).status_code == 422


def test_past_dates_can_be_edited(client):
    r = client.put("/api/schedule/exceptions/2020-01-06", json={"slots": [{"start": "08:00", "end": "09:00"}]})
    assert r.status_code == 200


def test_schedules_are_per_user(client):
    client.put("/api/schedule/routine", json={"slots": [slot(0, "13:00", "15:00")]})
    client.who["u"] = "dr_b"
    assert client.get("/api/schedule/routine").json()["slots"] == []


def test_requires_sign_in(client):
    client.who["u"] = None
    assert client.get("/api/schedule/routine").status_code == 401


def test_bad_date(client):
    assert client.get("/api/schedule/week", params={"start": "nope"}).status_code == 422
