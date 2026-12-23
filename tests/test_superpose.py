import numpy as np
import pytest

from kinemetra.compare import Lift, key_reference
from kinemetra.pose.skeleton import INDEX, N_POINTS
from kinemetra.reps import Rep
from kinemetra.superpose import anchor, frames_at, rep_lift, sample, superpose


def _lift(label, n, ankle, facing, fps=30.0):
    points = np.zeros((n, N_POINTS, 2))
    points[:] = ankle
    hip = INDEX["r_hip"]
    points[:, hip] = np.add(ankle, (10 * facing, -50))
    points[:, hip, 1] += np.linspace(0, 20, n)          # l'anca scende
    return Lift(label, fps, {}, {}, 0, n - 1, [], points, np.zeros((n, N_POINTS), bool), "right", facing)


def test_caviglie_sovrapposte_specchio_e_nessuna_scala():
    a, b = _lift("A", 21, (100, 200), 1), _lift("B", 41, (500, 80), -1)
    s = superpose(a, b)
    ankle, hip = INDEX["r_ankle"], INDEX["r_hip"]
    assert s.mirrored and np.allclose(s.a[:, ankle], 0) and np.allclose(s.b[:, ankle], 0)
    assert np.allclose(s.a, s.b)        # stesso movimento, durata e posizione diverse, verso opposto
    assert s.a[0, hip, 0] == pytest.approx(10) and s.a[0, hip, 1] == pytest.approx(-50)
    assert s.frames_a[-1] == 20 and s.frames_b[-1] == 40 and s.x[-1] == 100
    assert s.box() == pytest.approx((0, 10, -50, 0))


def test_una_rep_in_tempo_reale_e_frame_vicini_a_buchi():
    a = _lift("A", 91, (100, 200), 1)
    one, two = rep_lift(a, Rep(10, 40), "uno"), rep_lift(a, Rep(50, 90), "due")
    s = superpose(one, two, "real")
    assert not s.mirrored and s.x[-1] == pytest.approx(40 / 30)
    assert np.isnan(s.a[-1]).all() and np.isfinite(s.b[-1]).all()     # la piu' corta finisce prima
    a.points[11] = np.nan
    pts, _bad = sample(a, np.array([10.0, 10.5]))
    assert np.isfinite(pts[0]).all() and np.isnan(pts[1]).all()


def test_senza_caviglia_avvisa():
    a = _lift("A", 10, (1, 1), 1)
    a.points[:, INDEX["r_ankle"]] = np.nan
    with pytest.raises(ValueError):
        anchor(a)


def test_allineamento_per_punti_chiave():
    values = {"knee": np.zeros(100)}
    a = Lift("A", 30.0, values, values, 0, 40, [10])
    b = Lift("B", 30.0, values, values, 0, 60, [40])
    x = key_reference(a, b)[1] / 100                              # il fondo di A e di B insieme
    assert frames_at(a, b, x, "keys") == pytest.approx((10, 40))
    assert frames_at(a, b, 1.0, "keys") == pytest.approx((40, 60))
