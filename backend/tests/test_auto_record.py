"""Auto-record rules (backend/services/auto_record.py), with plain timestamps.

The user's spec: no recording while out of body; start on entering; pause
only once we are SURE we're out; same file resumes on re-entry; past the stop
threshold the file is closed and the next entry opens a new one -- one video
per patient."""
from backend.services.auto_record import PAUSE_CONFIRM_S, AutoRecord, Settings


def _ar(**kw):
    a = AutoRecord()
    a.configure(Settings(**{"enabled": True, "case_id": "c1", "stop_s": 60.0, **kw}))
    return a


def test_nothing_recorded_while_out_then_starts_on_entry():
    a = _ar()
    a.note(False, 0.0)
    for t in (0.0, 3.0, 10.0):
        assert a.step("none", t) is None
    a.note(True, 11.0)
    assert a.step("none", 11.0) == "start"


def test_brief_exit_does_not_pause():
    a = _ar()
    a.note(True, 0.0)
    a.note(False, 10.0)
    assert a.step("recording", 10.0) is None
    assert a.step("recording", 10.0 + PAUSE_CONFIRM_S - 0.1) is None
    assert not a.confirmed_out(10.0 + PAUSE_CONFIRM_S - 0.1)
    a.note(True, 14.0)
    assert a.step("recording", 14.0) is None


def test_confirmed_exit_pauses_and_reentry_resumes_same_file():
    a = _ar()
    a.note(True, 0.0)
    a.note(False, 10.0)
    assert a.step("recording", 10.0 + PAUSE_CONFIRM_S) == "pause"
    assert a.confirmed_out(10.0 + PAUSE_CONFIRM_S)
    assert a.step("paused", 30.0) is None
    a.note(True, 31.0)
    assert not a.confirmed_out(31.0)
    assert a.step("paused", 31.0) == "start"      # = resume the paused file


def test_long_exit_stops_once_and_next_entry_starts_new_file():
    a = _ar()
    a.note(True, 0.0)
    a.note(False, 100.0)
    assert a.step("recording", 105.0) == "pause"
    assert a.step("paused", 160.0) == "stop"
    assert a.step("none", 161.0) is None          # stays stopped while out
    assert a.step("none", 500.0) is None
    a.note(True, 600.0)
    assert a.step("none", 600.0) == "start"


def test_kiosk_waits_for_the_new_case_id_before_starting():
    a = _ar(rotates_case=True)
    a.note(True, 0.0)
    a.note(False, 10.0)
    assert a.step("paused", 70.0) == "stop"
    a.note(True, 80.0)
    assert a.step("none", 80.0) is None           # old case id still set
    a.configure(Settings(enabled=True, case_id="c2", stop_s=60.0, rotates_case=True))
    assert a.step("none", 81.0) == "start"


def test_filter_off_means_always_inside():
    a = _ar(filter=False)
    a.note(False, 0.0)
    assert a.step("none", 0.0) == "start"
    assert a.step("recording", 1000.0) is None
    assert not a.confirmed_out(1000.0)


def test_disabled_never_acts():
    a = _ar(enabled=False)
    a.note(True, 0.0)
    assert a.step("none", 0.0) is None


def test_no_case_id_no_start():
    a = _ar(case_id="")
    a.note(True, 0.0)
    assert a.step("none", 0.0) is None


def test_settings_from_msg_clamps_junk():
    s = Settings.from_msg({"enabled": 1, "stop_ms": 5, "source": "x", "case_id": "abc"})
    assert s.enabled and s.filter and s.stop_s == 60.0 and s.source == "camera" and s.case_id == "abc"
    assert Settings.from_msg({"filter": False, "stop_ms": 120000}).stop_s == 120.0
    assert Settings.from_msg({"filter": False}).filter is False
