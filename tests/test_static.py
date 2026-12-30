import numpy as np

from kinemetra.tracking.static import static_track


class Detector:
    def __init__(self, seq):
        self.seq = iter(seq)

    def detect(self, frame):
        return np.array([next(self.seq)], float)


def test_still_athlete_gets_one_box_covering_all_positions():
    low, high, half = [50, 140, 150, 270], [60, 40, 140, 272], [50, 40, 150, 140]
    t = static_track(range(150), Detector([low] * 4 + [high] * 5 + [half]), (100, 200), 0, 150)
    assert t.boxes[0][1] < 40 and t.boxes[0][3] > 272 and (t.boxes == t.boxes[0]).all()


def test_moving_athlete_falls_back():
    seq = [[50 + 60 * k, 40, 150 + 60 * k, 270] for k in range(10)]
    assert static_track(range(150), Detector(seq), (100, 200), 0, 150) is None
