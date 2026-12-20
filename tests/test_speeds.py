import pytest

from kinemetra.ui import speeds


@pytest.mark.parametrize("text,expected", [("0,35", 0.35), ("0.3x", 0.3), (" 35% ", 0.35), ("1", 1.0),
                                           ("2", 2.0), ("0,05", 0.05)])
def test_parse_accepts_common_forms(text, expected):
    assert speeds.parse(text) == pytest.approx(expected)


@pytest.mark.parametrize("text", ["", "abc", "0", "0,01", "2,5", "8", "-1"])
def test_parse_rejects_invalid_or_out_of_range(text):
    assert speeds.parse(text) is None


def test_fmt_uses_italian_comma():
    assert speeds.fmt(0.35) == "0,35x" and speeds.fmt(1.0) == "1x"


def test_merged_sorted_unique():
    assert speeds.merged([1.0, 0.5, 0.5], 0.35) == [0.35, 0.5, 1.0]


def test_default_has_the_requested_slow_values():
    assert 0.3 in speeds.DEFAULT and 0.4 in speeds.DEFAULT and speeds.DEFAULT == sorted(speeds.DEFAULT)


def test_default_goes_up_to_2x_with_small_steps_above_1x():
    assert [v for v in speeds.DEFAULT if v > 1] == [1.05, 1.15, 1.25, 1.5, 2.0] and speeds.MAX == 2.0
