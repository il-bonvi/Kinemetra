import numpy as np
import pytest

from kinemetra.tracking import select_at_click, track_athlete
from kinemetra.tracking.boxes import iou
from kinemetra.tracking.tracker import DETECTED, NOT_TRACKED, PREDICTED, Track, merge_tracks


class ScriptedDetector:
    """Restituisce i riquadri preparati per ogni frame, nell'ordine di chiamata."""

    def __init__(self, per_frame):
        self.per_frame = per_frame
        self.i = 0

    def detect(self, frame):
        out = self.per_frame[self.i]
        self.i += 1
        return np.array(out, dtype=float).reshape(-1, 4)


def box(cx, cy=200, w=60, h=160):
    return [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]


def frames(n):
    return [None] * n


def test_iou_basic():
    a = np.array(box(100))
    assert iou(a, a) == pytest.approx(1)
    assert iou(a, np.array(box(1000))) == 0


def test_select_prefers_center_over_smaller_box():
    big = box(300, 200, 120, 320)       # atleta in primo piano
    small = box(300, 120, 40, 100)      # persona dietro, contenuta nel riquadro grande
    assert select_at_click(np.array([big, small]), (300, 205)) == 0


def test_select_click_near_but_outside():
    assert select_at_click(np.array([box(100)]), (100, 300)) == 0  # sotto i piedi, vicino


def test_select_click_too_far_and_no_people():
    with pytest.raises(ValueError):
        select_at_click(np.array([box(100)]), (900, 900))
    with pytest.raises(ValueError):
        select_at_click(np.empty((0, 4)), (10, 10))


def test_follows_athlete_ignoring_bystander():
    athlete = [box(100 + 8 * i) for i in range(20)]
    bystander = [box(400 - 3 * i) for i in range(20)]
    det = ScriptedDetector([[a, b] for a, b in zip(athlete, bystander)])
    tr = track_athlete(frames(20), det, (100, 200))
    assert (tr.status == DETECTED).all()
    assert np.allclose(tr.boxes, np.array(athlete))


def test_crossing_people_keeps_identity():
    n = 30
    athlete = [box(100 + 10 * i) for i in range(n)]        # va a destra
    other = [box(390 - 10 * i) for i in range(n)]          # va a sinistra, si incrociano
    det = ScriptedDetector([[o, a] if i % 2 else [a, o]
                            for i, (a, o) in enumerate(zip(athlete, other))])
    tr = track_athlete(frames(n), det, (100, 200))
    assert np.allclose(tr.boxes, np.array(athlete))


def test_missed_detections_are_predicted_then_recovered():
    athlete = [box(100 + 6 * i) for i in range(20)]
    per_frame = [[a] for a in athlete]
    for i in (8, 9, 10):
        per_frame[i] = []
    tr = track_athlete(frames(20), ScriptedDetector(per_frame), (100, 200))
    assert list(tr.status[8:11]) == [PREDICTED] * 3
    assert tr.status[11] == DETECTED
    assert np.allclose(tr.boxes[8:11, 0], np.array(athlete)[8:11, 0], atol=10)


def test_long_loss_becomes_not_tracked():
    per_frame = [[box(100)]] + [[] for _ in range(10)]
    tr = track_athlete(frames(11), ScriptedDetector(per_frame), (100, 200), max_lost=3)
    assert list(tr.status[1:4]) == [PREDICTED] * 3
    assert (tr.status[4:] == NOT_TRACKED).all() and np.isnan(tr.boxes[4:]).all()


def test_start_frame_offset():
    per_frame = [[box(100)] for _ in range(3)]
    tr = track_athlete(frames(5), ScriptedDetector(per_frame), (100, 200), start=2)
    assert list(tr.status[:2]) == [NOT_TRACKED] * 2 and tr.status[2] == DETECTED


def test_to_dict_is_json_serializable():
    import json

    tr = track_athlete(frames(2), ScriptedDetector([[box(100)], []]), (100, 200))
    assert json.loads(json.dumps(tr.to_dict()))["start_frame"] == 0


def test_lost_athlete_is_not_replaced_by_someone_else():
    per_frame = [[box(100)]] + [[] for _ in range(3)] + [[box(600)] for _ in range(6)]  # un altro, altrove
    tr = track_athlete(frames(10), ScriptedDetector(per_frame), (100, 200), max_lost=2)
    assert (tr.status[4:] == NOT_TRACKED).all() and np.isnan(tr.boxes[4:]).all()


def test_merge_tracks_keeps_old_before_new_start():
    old = track_athlete(frames(8), ScriptedDetector([[box(100)]] + [[]] * 7), (100, 200), max_lost=2)
    new = track_athlete(frames(8), ScriptedDetector([[box(300)]] * 3), (300, 200), start=5)
    m = merge_tracks(old, new)
    assert isinstance(m, Track) and m.start == 0
    assert list(m.status[:3]) == [DETECTED, PREDICTED, PREDICTED]
    assert (m.status[3:5] == NOT_TRACKED).all() and (m.status[5:] == DETECTED).all()
    assert np.allclose(m.boxes[5:], np.array([box(300)] * 3))


def test_keeps_searching_after_loss():
    det = ScriptedDetector([[box(100)]] + [[]] * 99)
    it = iter(range(100))
    tr = track_athlete(it, det, (100, 200), max_lost=2, n_frames=100)
    assert len(tr.status) == 100 and (tr.status[4:] == NOT_TRACKED).all()
    assert next(it, None) is None  # legge tutto: l'atleta può ricomparire
