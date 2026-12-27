import numpy as np
import pytest

from kinemetra.compare import Lift
from kinemetra.series import build_series


def lift(offset, n=30, start=0, end=29):
    v = np.linspace(0, 90, n) + offset
    return Lift("r", 30.0, {"knee": v}, {"knee": np.zeros(n, bool)}, start, end)


def test_mean_and_spread_over_the_reliable_reps():
    s = build_series([lift(0), lift(10), lift(20, n=60, end=59)])
    assert s.keys == ["knee"] and s.curves["knee"].shape == (3, len(s.x))
    np.testing.assert_allclose(s.mean["knee"], np.linspace(10, 100, len(s.x)))
    np.testing.assert_allclose(s.sd["knee"], 10.0)


def test_unreliable_samples_are_left_out():
    bad = lift(10)
    bad.unreliable["knee"][:] = True
    two = build_series([lift(0), lift(20), bad])
    np.testing.assert_allclose(two.mean["knee"][0], 10.0)
    assert np.isnan(two.sd["knee"]).all()               # solo 2 rep affidabili
    assert np.isnan(build_series([lift(0), bad]).mean["knee"]).all()


def test_one_rep_is_not_a_series():
    with pytest.raises(ValueError):
        build_series([lift(0)])
