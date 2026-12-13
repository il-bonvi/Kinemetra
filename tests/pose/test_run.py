import numpy as np

from kinemetra.pose import estimate_video
from kinemetra.pose.skeleton import INDEX, N_POINTS
from kinemetra.tracking.tracker import Track


class FakeBackend:
    name = "fake"

    def estimate(self, frame, box):
        p = np.ones((N_POINTS, 3), dtype=np.float32)
        p[:, 0] = box[0]
        return p


def test_estimate_video_skips_untracked_frames():
    boxes = np.array([[10, 0, 50, 100], [np.nan] * 4, [30, 0, 70, 100]], dtype=float)
    track = Track(boxes, np.array([1, 0, 2], dtype=np.int8), 0)
    out = estimate_video([None] * 3, track, FakeBackend())
    assert out.shape == (3, N_POINTS, 3)
    assert out[0, INDEX["nose"], 0] == 10 and out[2, INDEX["nose"], 0] == 30
    assert np.isnan(out[1, :, :2]).all() and (out[1, :, 2] == 0).all()
