import numpy as np

from kinemetra.pose.skeleton import (BONES, HALPE26, INDEX, MEASURED, N_POINTS, empty_points,
                                     from_halpe26)


def test_all_measured_points_mapped_and_bones_valid():
    assert set(HALPE26) == set(MEASURED)
    assert all(a in INDEX and b in INDEX for a, b in BONES)
    assert len(set(HALPE26.values())) == len(HALPE26)


def test_from_halpe26_maps_indices_and_derives():
    k = np.stack([np.arange(26, dtype=float), 2 * np.arange(26, dtype=float)], axis=1)
    s = np.linspace(0.1, 0.9, 26)
    p = from_halpe26(k, s)
    assert p.shape == (N_POINTS, 3)
    # tallone sinistro = Halpe 24, punta destra = 21
    assert tuple(p[INDEX["l_heel"], :2]) == (24, 48)
    assert tuple(p[INDEX["r_toe"], :2]) == (21, 42)
    # centro anche = media delle anche (11 e 12), collo = media delle spalle (5 e 6)
    assert tuple(p[INDEX["hip_center"], :2]) == (11.5, 23)
    assert tuple(p[INDEX["neck"], :2]) == (5.5, 11)
    assert np.isclose(p[INDEX["hip_center"], 2], min(s[11], s[12]))


def test_empty_points():
    e = empty_points()
    assert np.isnan(e[:, :2]).all() and (e[:, 2] == 0).all()
