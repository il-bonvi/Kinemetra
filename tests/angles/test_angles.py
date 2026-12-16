import numpy as np
import pytest

from kinemetra.angles import compute_angles, list_presets, load_preset
from kinemetra.angles.geometry import (joint_angle, lines_angle, segment_horizontal,
                                       segment_vertical)
from kinemetra.angles.preset import parse_preset, resolve_point
from kinemetra.pose.skeleton import INDEX, N_POINTS
from kinemetra.processing.pipeline import Processed


def P(*xy):
    return np.array([xy], dtype=float)


def test_knee_extension_and_flexion():
    assert joint_angle(P(0, 0), P(0, 50), P(0, 100))[0] == pytest.approx(0)
    assert joint_angle(P(0, 0), P(0, 50), P(50, 50))[0] == pytest.approx(90)
    assert joint_angle(P(0, 0), P(0, 50), P(0, 100), internal=True)[0] == pytest.approx(180)


def test_ankle_dorsiflexion_positive():
    flat = joint_angle(P(0, 0), P(0, 50), P(50, 50), "dorsiflexion")[0]
    dorsi = joint_angle(P(0, 0), P(0, 50), P(50, 40), "dorsiflexion")[0]
    plantar = joint_angle(P(0, 0), P(0, 50), P(50, 60), "dorsiflexion")[0]
    assert flat == pytest.approx(0) and dorsi == pytest.approx(11.31, abs=0.01) and plantar < 0


def test_raw_shoulder():
    # braccio lungo il busto: anca-spalla-gomito con gomito sotto la spalla = 0
    assert joint_angle(P(0, 100), P(0, 0), P(0, 50), "raw")[0] == pytest.approx(0)
    assert joint_angle(P(0, 100), P(0, 0), P(0, -50), "raw")[0] == pytest.approx(180)


def test_trunk_vertical_sign_follows_facing():
    hip, shoulder = P(0, 100), P(30, 0)
    assert segment_vertical(hip, shoulder, 1)[0] == pytest.approx(16.7, abs=0.05)
    assert segment_vertical(hip, shoulder, -1)[0] == pytest.approx(-16.7, abs=0.05)
    assert segment_vertical(P(0, 100), P(0, 0), 1)[0] == pytest.approx(0)


def test_shin_positive_when_knee_forward_either_point_order():
    knee, ankle = P(20, 0), P(0, 100)  # ginocchio avanti (atleta a destra)
    assert segment_vertical(knee, ankle, 1)[0] == pytest.approx(11.31, abs=0.01)
    assert segment_vertical(ankle, knee, 1)[0] == pytest.approx(11.31, abs=0.01)


def test_thigh_horizontal():
    assert segment_horizontal(P(0, 0), P(0, 50), 1)[0] == pytest.approx(90)   # in piedi
    assert segment_horizontal(P(0, 0), P(50, 0), 1)[0] == pytest.approx(0)    # parallela
    assert segment_horizontal(P(0, 0), P(50, -20), 1)[0] == pytest.approx(-21.8, abs=0.05)
    assert segment_horizontal(P(100, 0), P(50, -20), -1)[0] == pytest.approx(-21.8, abs=0.05)


def test_ankle_lines_zero_when_standing_flat_regardless_of_ankle_height():
    # tibia verticale, piede orizzontale (tallone->punta): 0 anche se la punta e' sotto la caviglia
    ankle, knee, heel, toe = P(0, 90), P(0, 40), P(-10, 100), P(30, 100)
    assert lines_angle(ankle, knee, heel, toe)[0] == pytest.approx(0)
    # tibia inclinata in avanti (ginocchio avanti) = dorsiflessione positiva
    assert lines_angle(ankle, P(20, 40), heel, toe)[0] > 0
    assert lines_angle(ankle, P(-20, 40), heel, toe)[0] < 0


def test_trunk_continuous_through_horizontal():
    hip = P(0, 100)
    above = segment_vertical(hip, P(100, 99), 1)[0]
    below = segment_vertical(hip, P(100, 101), 1)[0]
    assert 89 < above < 90 < below < 91          # nessun salto a -90
    assert segment_vertical(hip, P(96, 126), 1)[0] == pytest.approx(105.2, abs=0.1)  # spalle sotto le anche


def test_thigh_continuous_through_vertical():
    a = segment_horizontal(P(0, 0), P(1, 50), 1)[0]
    b = segment_horizontal(P(0, 0), P(-1, 50), 1)[0]
    assert 88 < a < 90 < b < 92                   # nessun salto a -90


def test_bundled_presets_load():
    names = list_presets()
    assert {"squat", "deadlift", "lunge", "power_clean", "olympic"} <= set(names)
    for n in names:
        assert load_preset(n).angles


def test_parse_errors():
    ok = {"name": "x", "angles": [{"id": "k", "type": "joint", "points": ["hip", "knee", "ankle"]}]}
    parse_preset(ok)
    for bad in (
        {"name": "x", "angles": [{"id": "k", "type": "joint", "points": ["hip", "knee"]}]},
        {"name": "x", "angles": [{"id": "k", "type": "segment", "points": ["hip", "knee"]}]},
        {"name": "x", "angles": [{"id": "k", "type": "joint", "points": ["hip", "knee", "gamba"]}]},
        {"name": "x", "angles": [{"id": "k", "type": "lines", "points": ["ankle", "knee", "heel"]}]},
        {"name": "x", "side": "up", "angles": []},
        {"name": "x", "angles": [ok["angles"][0], ok["angles"][0]]},
    ):
        with pytest.raises(ValueError):
            parse_preset(bad)
    with pytest.raises(ValueError):
        load_preset("non_esiste")


def _proc(n=3, side="right", facing=1):
    pts = np.zeros((n, N_POINTS, 3), dtype=np.float32)
    # lato destro in piedi, atleta rivolto a destra: anca (0,0), ginocchio (0,50), caviglia (0,100)
    for s in "lr":
        pts[:, INDEX[f"{s}_hip"], :2] = (0, 0)
        pts[:, INDEX[f"{s}_knee"], :2] = (0, 50)
        pts[:, INDEX[f"{s}_ankle"], :2] = (0, 100)
        pts[:, INDEX[f"{s}_shoulder"], :2] = (0, -80)
        pts[:, INDEX[f"{s}_toe"], :2] = (30, 100)
        pts[:, INDEX[f"{s}_heel"], :2] = (-10, 100)
    pts[:, :, 2] = 1
    return Processed(pts, pts.copy(), np.zeros((n, N_POINTS), bool), np.zeros((n, N_POINTS), bool),
                     side, facing)


def test_compute_single_side_uses_near_side_and_ids():
    res = compute_angles(_proc(), load_preset("squat"), internal=False)
    assert res.sides == ("right",) and "knee" in res.values
    assert res.values["knee"] == pytest.approx([0, 0, 0])
    assert res.values["thigh"] == pytest.approx([90, 90, 90])
    assert res.values["trunk"] == pytest.approx([0, 0, 0])
    assert res.values["ankle"] == pytest.approx([0, 0, 0], abs=1e-6)
    assert not res.unreliable["knee"].any()


def test_compute_both_sides_marks_far_side_unreliable():
    res = compute_angles(_proc(), load_preset("squat"), side="both")
    assert "knee_l" in res.values and "knee_r" in res.values
    assert res.unreliable["knee_l"].all() and not res.unreliable["knee_r"].any()


def test_compute_unreliable_points_and_facing_errors():
    p = _proc()
    p.unreliable[1, INDEX["r_knee"]] = True
    res = compute_angles(p, load_preset("squat"))
    assert list(res.unreliable["knee"]) == [False, True, False]
    assert not res.unreliable["trunk"][1]  # il busto non usa il ginocchio
    with pytest.raises(ValueError):
        compute_angles(_proc(facing=0), load_preset("squat"))
    assert compute_angles(_proc(facing=0), load_preset("squat"), facing=1).facing == 1


def test_resolve_point():
    assert resolve_point("knee", "left") == INDEX["l_knee"]
    assert resolve_point("nose", "right") == INDEX["nose"]


def test_anchors_expose_points_for_drawing():
    res = compute_angles(_proc(), load_preset("squat"), internal=False)
    kind, idx, ext = res.anchors["knee"]
    assert kind == "joint" and idx == (INDEX["r_hip"], INDEX["r_knee"], INDEX["r_ankle"]) and ext
    assert not compute_angles(_proc(), load_preset("squat")).anchors["knee"][2]  # default: interno
    assert res.anchors["trunk"][0] == "segment" and res.anchors["ankle"][0] == "lines"
    assert set(res.anchors) == set(res.values)


def test_default_is_internal_angle():
    res = compute_angles(_proc(), load_preset("squat"))
    assert res.internal
    assert res.values["knee"] == pytest.approx([180, 180, 180])  # gamba distesa
    assert res.values["ankle"] == pytest.approx([90, 90, 90])  # tibia perpendicolare al piede
    assert res.values["trunk"] == pytest.approx([0, 0, 0])  # i segmenti non cambiano


def test_joint_signed_goes_past_180_without_flipping():
    from kinemetra.angles.geometry import joint_angle, joint_signed

    n = 61
    t = np.linspace(0, 1, n)
    knee_x = 12 * np.sin(np.pi * t) * 1.0               # ginocchio in avanti...
    knee_x = np.where(t < 0.5, 25 * (0.5 - t) * 2, -6 * (t - 0.5) * 2)  # ...poi oltre la linea anca-caviglia
    hip = np.tile([0.0, 0.0], (n, 1))
    ankle = np.tile([0.0, 100.0], (n, 1))
    knee = np.column_stack([knee_x, np.full(n, 50.0)])
    v = joint_signed(hip, knee, ankle)
    assert v[0] < 180 and v.max() > 180 and v[-1] > 180            # nessun ritorno sotto 180 dopo l'estensione
    assert np.all(np.diff(v) >= -1e-6)                              # cresce senza salti
    assert v[-1] == pytest.approx(180 + 2 * np.degrees(np.arctan(6 / 50)), abs=0.5)
    # lo stesso movimento, specchiato (atleta rivolto a sinistra): stessi valori
    mirror = joint_signed(hip, knee * [-1, 1], ankle)
    assert np.allclose(mirror, v, atol=1e-6)
    # senza `signed` resta l'angolo non orientato (ribaltato)
    assert joint_angle(hip, knee, ankle, internal=True)[-1] < 180
