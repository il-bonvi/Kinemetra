import pytest

from kinemetra.ui.segments import SegmentList
from kinemetra.ui.timecode import format_time


def test_add_sorts_and_returns_position():
    s = SegmentList()
    assert s.add(50, 80) == 0
    assert s.add(10, 20) == 0
    assert [(x.start, x.end) for x in s] == [(10, 20), (50, 80)]
    assert s[1].n_frames == 31


@pytest.mark.parametrize("a,b", [(-1, 5), (6, 5)])
def test_add_rejects_invalid(a, b):
    with pytest.raises(ValueError):
        SegmentList().add(a, b)


def test_add_rejects_duplicate_but_not_overlap():
    s = SegmentList()
    s.add(1, 10)
    s.add(5, 15)
    with pytest.raises(ValueError):
        s.add(1, 10)


def test_pending_and_remove(tmp_path):
    s = SegmentList()
    s.add(0, 4)
    s.add(10, 14)
    s[0].output = tmp_path / "x.mp4"
    assert [x.start for x in s.pending()] == [10]
    s.remove(1)
    assert len(s) == 1


def test_format_time_rounding_never_shows_60_seconds():
    assert format_time(0, 25) == "00:00.00"
    assert format_time(59996, 1000) == "01:00.00"
    assert format_time(26, 25) == "00:01.04"
