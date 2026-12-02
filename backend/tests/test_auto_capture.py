"""Auto-capture rules (backend/services/auto_capture.py): scripted frames in,
captures out. Same expectations as the browser's maybeAutoCapture."""
import numpy as np

from backend.services.auto_capture import (
    FILE_MIN_S, REFRESH_S, AutoCapture, CaptureSettings, TemporalGate, frame_score, sharpness,
)

IMG = np.zeros((100, 100, 3), np.uint8)
BOX = {"bbox": [10, 10, 40, 40], "conf": 0.8}


def make(**kw):
    a = AutoCapture()
    a.configure(CaptureSettings(enabled=True, case_id="c1", **kw))
    return a


def feed(a, script):
    """script: list of (time_s, has_box, sharpness). Returns [(t, kind, sharp)]."""
    out = []
    for t, has_box, sharp in script:
        img = np.full((100, 100, 3), int(sharp), np.uint8) if has_box else None
        for c in a.step([BOX] if has_box else [], img, t, sharp=sharp):
            out.append((t, c.kind, int(c.img[0, 0, 0])))
    return out


def test_first_at_once_then_best_after_the_window():
    got = feed(make(), [(0.0, True, 5), (0.5, True, 25), (FILE_MIN_S, True, 10)])
    assert got == [(0.0, "first", 5), (FILE_MIN_S, "best", 25)]


def test_single_frame_files_only_first():
    got = feed(make(), [(0.0, True, 5), (0.5, False, 0), (2.0, False, 0)])
    assert got == [(0.0, "first", 5)]


def test_short_appearance_still_files_best_when_it_ends():
    got = feed(make(), [(0.0, True, 5), (0.3, True, 20), (0.4, False, 0), (1.5, False, 0)])
    assert got == [(0.0, "first", 5), (1.5, "best", 20)]


def test_gap_under_a_second_is_the_same_appearance():
    got = feed(make(), [(0.0, True, 5), (0.5, False, 0), (0.9, True, 6)])
    assert [k for _, k, _ in got] == ["first"]


def test_long_look_is_refreshed():
    script = [(t / 2, True, 10) for t in range(0, 2 * int(FILE_MIN_S + REFRESH_S) + 1)]
    kinds = [k for _, k, _ in feed(make(), script)]
    assert kinds == ["first", "best", "best"]


def test_disabled_files_nothing():
    a = AutoCapture()
    assert feed(a, [(0.0, True, 5), (2.0, True, 5)]) == []


def test_new_case_starts_a_new_appearance():
    a = make()
    feed(a, [(0.0, True, 5)])
    a.configure(CaptureSettings(enabled=True, case_id="c2"))
    assert [k for _, k, _ in feed(a, [(0.1, True, 5)])] == ["first"]


def test_shown_applies_the_confidence_slider():
    a = make(conf_min=0.5)
    assert a.shown([{"bbox": [0, 0, 1, 1], "conf": 0.4}, BOX]) == [BOX]


def test_persistence_filter_matches_temporal_ts():
    g = TemporalGate("gentle")  # 2 of 3
    assert g.filter([BOX]) == []
    assert g.filter([BOX]) == [BOX]
    assert g.filter([]) == []
    assert g.filter([BOX]) == [BOX]   # 2 of last 3 still
    a = make(temporal="heuristic")
    assert a.shown([BOX]) == [] and a.shown([BOX]) == [BOX]


def test_sharper_frame_scores_higher():
    rng = np.random.default_rng(0)
    sharp = (rng.random((200, 200, 3)) * 255).astype(np.uint8)
    flat = np.full((200, 200, 3), 128, np.uint8)
    assert sharpness(sharp) > sharpness(flat) == 0.0
    assert frame_score(30, [BOX], 100, 100) > frame_score(5, [BOX], 100, 100)
