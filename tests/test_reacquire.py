import numpy as np

from kinemetra.tracking.tracker import DETECTED, NOT_TRACKED, track_athlete

FULL, HALF, OTHER = [50, 40, 150, 270], [50, 40, 150, 140], [400, 40, 500, 270]


def test_half_body_is_rejected_and_athlete_is_reacquired():
    seen = [[FULL]] * 10 + [[HALF, OTHER]] * 60 + [[FULL, OTHER]] * 10

    class Detector:
        i = 0

        def detect(self, frame):
            self.i += 1
            return np.array(seen[self.i - 1], float)

    t = track_athlete(range(80), Detector(), (100, 150), n_frames=80)
    assert t.status[50] == NOT_TRACKED
    assert (t.status[70:] == DETECTED).all()
    assert np.allclose(t.boxes[70:], FULL)
