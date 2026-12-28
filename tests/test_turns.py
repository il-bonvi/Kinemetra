import numpy as np

from kinemetra.pose.skeleton import INDEX, N_POINTS
from kinemetra.turns import joint_turns, turning_points


def test_inversioni_senza_i_tremolii():
    t = np.r_[np.linspace(0, 100, 20), np.linspace(100, 20, 20), np.linspace(20, 90, 20)]
    t += np.tile([0.0, 1.5], 30)                       # tremolio sotto soglia
    found = turning_points(t, 10)
    assert [top for _f, top in found] == [True, False]
    assert abs(found[0][0] - 19) <= 1 and abs(found[1][0] - 39) <= 1
    assert turning_points(np.linspace(0, 100, 30), 10) == []        # solo salita: nessuna inversione
    assert turning_points(np.full(30, 5.0), 10) == []


def test_anca_per_rep_con_la_y_dello_schermo():
    y = np.r_[np.linspace(200, 100, 20), np.linspace(100, 180, 20), np.linspace(180, 100, 20)]
    points = np.zeros((60, N_POINTS, 2))
    points[:, INDEX["r_hip"], 1] = y
    points[:, INDEX["r_shoulder"], 1] = y - 100        # busto di 100 pixel: soglia 10
    bad = np.zeros((60, N_POINTS), bool)
    turns = joint_turns(points, bad, "right", [(0, 59)])
    assert [(t.top, t.number) for t in turns] == [(True, 1), (False, 2)]     # alto, poi il fondo
    assert joint_turns(points, bad, "right", []) == turns
    assert joint_turns(points, bad, "right", [(25, 59)])[0].frame == 39
