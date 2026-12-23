"""Videos are only saved Sunday-Wednesday 12:45-16:00 Tehran time."""
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from backend.routes import recordings
from backend.services import record_window
from backend.services.record_window import DEFAULT, TZ, parse, refusal

W = parse(DEFAULT)


def tehran(y, m, d, hh, mm):
    return datetime(y, m, d, hh, mm, tzinfo=TZ)


# 2026-12-20 is a Sunday, 12-23 Wednesday, 12-24 Thursday, 12-19 Saturday.
@pytest.mark.parametrize("day,hh,mm,ok", [
    (20, 12, 45, True),    # Sunday, opening minute
    (20, 12, 44, False),   # Sunday, a minute early
    (23, 15, 59, True),    # Wednesday, last minute
    (23, 16, 0, False),    # Wednesday, closed at 16:00
    (24, 13, 0, False),    # Thursday
    (19, 13, 0, False),    # Saturday
    (22, 14, 0, True),     # Tuesday
])
def test_default_window(day, hh, mm, ok):
    assert W.allows(tehran(2026, 12, day, hh, mm)) is ok


def test_uses_tehran_time_not_server_utc():
    # 09:30 UTC on a Monday = 13:00 in Tehran: allowed.
    assert W.allows(datetime(2026, 12, 21, 9, 30, tzinfo=timezone.utc))
    # 13:00 UTC = 16:30 in Tehran: closed.
    assert not W.allows(datetime(2026, 12, 21, 13, 0, tzinfo=timezone.utc))


def test_off_and_custom_values():
    assert parse("always") is None
    w = parse("sat,thu 08:00-09:00")
    assert w.allows(tehran(2026, 12, 19, 8, 30))      # Saturday
    assert not w.allows(tehran(2026, 12, 20, 8, 30))  # Sunday


@pytest.mark.parametrize("bad", ["sun-wed", "wed-sun 12:00-13:00", "xyz 12:00-13:00", "sun 16:00-12:45"])
def test_bad_values_are_rejected(bad):
    with pytest.raises((ValueError, KeyError)):
        parse(bad)


def test_bad_env_falls_back_to_default_not_to_always(monkeypatch):
    monkeypatch.setenv("POLYP_RECORD_WINDOW", "nonsense")
    assert record_window.from_env() == W


def test_refusal_message():
    assert refusal(tehran(2026, 12, 20, 13, 0), W) is None
    msg = refusal(tehran(2026, 12, 24, 13, 0), W)
    assert "clinic hours" in msg
    assert refusal(tehran(2026, 12, 24, 13, 0), None) is None


def test_open_recording_refused_outside_hours(monkeypatch, tmp_path):
    monkeypatch.setattr(recordings, "DATA_DIR", tmp_path)
    monkeypatch.setattr(record_window, "refusal", lambda: "closed")
    with pytest.raises(HTTPException) as e:
        recordings.open_recording("case1", "u", "camera", "video/webm")
    assert e.value.status_code == 403
    assert not any(tmp_path.iterdir())  # nothing written


def test_open_recording_allowed_inside_hours(monkeypatch, tmp_path):
    monkeypatch.setattr(recordings, "DATA_DIR", tmp_path)
    monkeypatch.setattr(record_window, "refusal", lambda: None)
    meta = recordings.open_recording("case1", "u", "camera", "video/webm")
    assert meta["status"] == "recording"
