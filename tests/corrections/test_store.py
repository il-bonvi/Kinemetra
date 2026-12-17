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
