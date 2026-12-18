import numpy as np
import pytest

from kinemetra.corrections import (AUTO, CONFIRMED, CORRECTED, Corrections, corrections_path,
                                   load_corrections, save_corrections)
from kinemetra.io import CacheMeta, save_cache
from kinemetra.pose.skeleton import INDEX, N_POINTS
from kinemetra.tracking.tracker import Track


def _points(n=6):
    pts = np.zeros((n, N_POINTS, 3), dtype=np.float32)
    for name in ("l_hip", "r_hip", "l_shoulder", "r_shoulder"):
        pts[:, INDEX[name]] = (50, 50, 0.9)
    pts[:, INDEX["l_ankle"]] = (30, 90, 0.3)
    return pts


def test_status_flow():
    c = Corrections("fake")
    assert c.status(2) == AUTO and c.is_empty()
    c.move(2, "l_ankle", (33, 88), (30, 90))
    assert c.status(2) == CORRECTED and c.frames() == [2]
    c.confirm(2)
    assert c.status(2) == CONFIRMED
    c.confirm(4)                                   # rivisto senza correggere nulla
    assert c.status(4) == CONFIRMED and c.frames(CORRECTED) == []
    c.restore_frame(2)
    assert c.status(2) == AUTO and c.frames() == [4]


def test_restore_keeps_model_value_and_original_of_first_move():
    c = Corrections()
    c.move(1, "l_ankle", (33, 88), (30, 90))
    c.move(1, "l_ankle", (35, 85), (33, 88))       # secondo spostamento: l'originale resta il primo
    v = c.variations()[0]
    assert (v.dx, v.dy) == (5, -5) and v.distance == pytest.approx(7.071, abs=1e-3)
    c.restore(1, "l_ankle")
    assert c.point(1, "l_ankle") is None and c.status(1) == AUTO


def test_undo_redo():
    c = Corrections()
    c.move(0, "l_ankle", (1, 1), (0, 0))
    c.confirm(0)
    c.move(3, "r_knee", (9, 9), (8, 8))
    assert c.undo() == 3 and c.status(3) == AUTO
    assert c.undo() == 0 and c.status(0) == CORRECTED
    assert c.undo() == 0 and c.status(0) == AUTO and not c.can_undo()
    assert c.redo() == 0 and c.point(0, "l_ankle") == (1, 1)
    c.move(5, "l_toe", (2, 2), (1, 1))             # una modifica nuova svuota il «ripeti»
    assert not c.can_redo()
    assert Corrections().undo() is None


def test_apply_overrides_sets_confidence_and_recomputes_derived():
    pts = _points()
    c = Corrections()
    c.move(2, "l_ankle", (33, 88), (30, 90))
    c.move(2, "l_hip", (60, 50), (50, 50))
    out = c.apply(pts)
    assert tuple(out[2, INDEX["l_ankle"]]) == (33, 88, 1.0)
    assert tuple(out[2, INDEX["hip_center"], :2]) == (55, 50)       # (60 + 50) / 2
    assert np.array_equal(out[3], pts[3]) and tuple(pts[2, INDEX["l_ankle"]]) == (30, 90, pytest.approx(0.3))
    assert np.array_equal(Corrections().apply(pts), pts)             # senza correzioni: identico
    c.move(99, "l_ankle", (1, 1), (0, 0))                            # frame oltre il video: ignorato
    c.apply(pts)


def test_bias_by_point_shows_systematic_error():
    c = Corrections()
    for f in range(4):
        c.move(f, "l_heel", (10 + f, 20 + 6), (10 + f, 20))          # sempre 6 px più in basso
    n, dx, dy, dist = c.bias_by_point()["l_heel"]
    assert (n, dx, dy, dist) == (4, 0, 6, 6)


def test_rejects_bad_input():
    c = Corrections()
    with pytest.raises(ValueError):
        c.move(0, "hip_center", (1, 1), (0, 0))                      # derivato: non correggibile
    with pytest.raises(ValueError):
        c.move(-1, "l_ankle", (1, 1), (0, 0))
    with pytest.raises(ValueError):
        c.move(0, "l_ankle", (float("nan"), 1), (0, 0))


def test_save_load_roundtrip_and_errors(tmp_path):
    video = tmp_path / "v.kinemetra.mp4"
    assert load_corrections(video) is None
    c = Corrections("rtmpose-halpe26-balanced")
    c.move(2, "l_ankle", (33.126, 88), (30, 90))
    c.confirm(2)
    c.confirm(5)
    save_corrections(video, c)
    assert corrections_path(video).name == "v.kinemetra.corr.json"
    assert not list(tmp_path.glob("*.tmp"))
    c2 = load_corrections(video)
    assert c2.model == c.model and c2.frames() == [2, 5]
    assert c2.point(2, "l_ankle") == (33.13, 88) and c2.status(5) == CONFIRMED
    corrections_path(video).write_text('{"version": 7}', encoding="utf-8")
    with pytest.raises(ValueError):
        load_corrections(video)
    corrections_path(video).write_text("non json", encoding="utf-8")
    with pytest.raises(ValueError):
        load_corrections(video)


def test_load_analysis_uses_corrections(tmp_path):
    from kinemetra import workflow as wf

    video = tmp_path / "v.kinemetra.mp4"
    n = 6
    pts = _points(n)
    for name in ("l_knee", "r_knee"):
        pts[:, INDEX[name]] = (50, 70, 0.9)
    boxes = np.tile(np.array([0, 0, 100, 120], dtype=np.float32), (n, 1))
    track = Track(boxes, np.ones(n, dtype=np.int8), 0)
    save_cache(video, pts, track, CacheMeta(fps=25.0, fps_fraction="25/1", n_frames=n, model="fake"))
    base = wf.load_analysis(video, (100, 120), filter_on=False)
    c = Corrections("fake")
    c.move(3, "l_ankle", (40, 95), (30, 90))
    save_corrections(video, c)
    fixed = wf.load_analysis(video, (100, 120), filter_on=False)
    i = INDEX["l_ankle"]
    assert tuple(fixed.proc.points[3, i, :2]) == (40, 95)
    assert tuple(base.proc.points[3, i, :2]) == (30, 90)


def test_occluded_flag_is_kept_and_saved(tmp_path):
    c = Corrections()
    c.move(1, "l_ankle", (33, 88), (30, 90), occluded=True)
    assert c.is_occluded(1, "l_ankle") and not c.is_interpolated(1, "l_ankle")
    c.move(1, "l_ankle", (34, 88), (0, 0))                     # occluded=None: il segno resta
    assert c.is_occluded(1, "l_ankle")
    c.move(1, "l_ankle", (34, 88), (0, 0), occluded=False)
    assert not c.is_occluded(1, "l_ankle")
    c.move(2, "l_toe", (5, 5), (4, 4), occluded=True)
    video = tmp_path / "v.kinemetra.mp4"
    save_corrections(video, c)
    c2 = load_corrections(video)
    assert c2.is_occluded(2, "l_toe") and not c2.is_occluded(1, "l_ankle")


def test_interpolate_between_two_corrected_frames():
    pts = _points(8)
    c = Corrections()
    c.move(1, "l_ankle", (10, 20), (30, 90), occluded=True)
    c.move(5, "l_ankle", (18, 36), (30, 90), occluded=True)
    c.move(3, "l_ankle", (99, 99), (30, 90))                   # già posizionato a mano: non si tocca
    assert c.interpolate(1, 5, "l_ankle", pts) == [2, 4]
    assert c.point(2, "l_ankle") == (12, 24) and c.point(4, "l_ankle") == (16, 32)
    assert c.point(3, "l_ankle") == (99, 99)
    assert c.is_interpolated(2, "l_ankle") and c.is_occluded(2, "l_ankle")
    assert c.status(2) == CORRECTED                            # da confermare prima di addestrare
    assert {v.frame for v in c.variations()} == {1, 3, 5}      # le interpolazioni non contano
    assert tuple(c.apply(pts)[2, INDEX["l_ankle"], :2]) == (12, 24)
    assert c.undo() == 2 and c.point(2, "l_ankle") is None and c.point(4, "l_ankle") is None
    assert c.point(3, "l_ankle") == (99, 99)                   # un solo annulla per tutta l'interpolazione
    assert c.redo() is not None and c.point(4, "l_ankle") == (16, 32)


def test_hold_puts_same_point_on_every_frame_of_range():
    pts = _points(8)
    c = Corrections()
    c.move(3, "l_ankle", (99, 99), (30, 90))                   # corretto a mano: viene sovrascritto
    c.move(1, "l_ankle", (10, 20), (30, 90), occluded=True)
    done = c.hold(1, 5, "l_ankle", (10, 20), pts, occluded=True, keep=1)
    assert done == [2, 3, 4, 5]
    assert all(c.point(f, "l_ankle") == (10, 20) for f in range(1, 6))
    assert c.is_occluded(4, "l_ankle") and c.is_interpolated(4, "l_ankle")
    assert c.point(6, "l_ankle") is None
    assert {v.frame for v in c.variations()} == {1}              # i frame riempiti non contano
    assert c.undo() == 2 and c.point(2, "l_ankle") is None and c.point(3, "l_ankle") == (99, 99)


def test_confirm_range_is_one_undo_and_skips_confirmed():
    c = Corrections()
    c.move(2, "l_ankle", (1, 2), (3, 4))
    c.confirm(3)
    assert c.confirm_range(range(1, 6)) == [1, 2, 4, 5]
    assert all(c.status(f) == CONFIRMED for f in range(1, 6))
    assert c.undo() == 1
    assert c.status(1) == AUTO and c.status(2) == CORRECTED and c.status(3) == CONFIRMED


def test_interpolate_needs_two_corrected_frames():
    c = Corrections()
    c.move(1, "l_ankle", (10, 20), (30, 90))
    with pytest.raises(ValueError):
        c.interpolate(1, 5, "l_ankle", _points(8))
    assert c.interpolate(1, 2, "l_ankle", _points(8)) == []    # nessun frame in mezzo


def test_loads_old_file_without_flags(tmp_path):
    video = tmp_path / "v.kinemetra.mp4"
    corrections_path(video).write_text(
        '{"version": 1, "model": "m", "frames": {"3": {"reviewed": false, "points": '
        '{"l_ankle": [1.0, 2.0, 0.0, 0.0]}}}}', encoding="utf-8")
    c = load_corrections(video)
    assert c.point(3, "l_ankle") == (1.0, 2.0) and not c.is_occluded(3, "l_ankle")


def test_stamp_and_points_at():
    pts = _points(4).copy()
    bad = np.ones((4, N_POINTS), dtype=bool)
    c = Corrections()
    c.move(1, "l_hip", (60, 50), (50, 50), occluded=True)
    assert c.points_at(1) == {"l_hip": 1} and c.points_at(2) == {}
    c.stamp(pts, bad)
    assert tuple(pts[1, INDEX["l_hip"], :2]) == (60, 50) and not bad[1, INDEX["l_hip"]] and bad[2, INDEX["l_hip"]]
    assert tuple(pts[1, INDEX["hip_center"], :2]) == (55, 50)


def test_load_analysis_keeps_corrected_point_exact_after_filter(tmp_path):
    from kinemetra import workflow as wf

    video = tmp_path / "v.kinemetra.mp4"
    n = 60
    pts = _points(n)
    pts[:, INDEX["l_ankle"]] = (30, 90, 0.9)
    boxes = np.tile(np.array([10, 10, 90, 110], dtype=np.float32), (n, 1))
    save_cache(video, pts, Track(boxes, np.ones(n, dtype=np.int8), 0),
               CacheMeta(fps=25.0, fps_fraction="25/1", n_frames=n, model="fake"))
    c = Corrections("fake")
    c.move(30, "l_ankle", (40, 95), (30, 90))
    save_corrections(video, c)
    a = wf.load_analysis(video, (100, 120), filter_on=True, cutoff_hz=3.0)
    assert tuple(a.proc.points[30, INDEX["l_ankle"], :2]) == (40, 95)     # esatto, nonostante il filtro
    assert 30.5 < a.proc.points[29, INDEX["l_ankle"], 0] < 40           # i vicini sono ammorbiditi dal filtro
