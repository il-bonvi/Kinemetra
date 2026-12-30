import numpy as np
import pytest

from kinemetra import repair
from kinemetra.io.cache import CacheMeta, load_cache, save_cache
from kinemetra.pose.skeleton import INDEX, N_POINTS
from kinemetra.tracking.tracker import Track


def test_repair_and_undo(tmp_path):
    cv2 = pytest.importorskip("cv2")
    video = tmp_path / "v.kinemetra.mp4"
    out = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 60, (200, 300))
    for _ in range(60):
        out.write(np.zeros((300, 200, 3), np.uint8))
    out.release()
    pose = np.ones((N_POINTS, 3), np.float32)
    for part, y in (("shoulder", 60), ("hip", 130), ("knee", 190), ("ankle", 250)):
        for side in "lr":
            pose[INDEX[f"{side}_{part}"], :2] = 100, y
    broken = np.tile(pose, (60, 1, 1))
    broken[20:30, :, 1] *= 0.5
    track = Track(np.tile([50.0, 40, 150, 270], (60, 1)), np.ones(60, np.int8), 0)
    save_cache(video, broken, track, CacheMeta(60, "60/1", 60, "rtmpose-halpe26-balanced"))

    class Backend:
        def estimate(self, frame, box):
            return pose.copy()

    assert repair.repair(video, Backend())[0] >= 10
    assert np.allclose(load_cache(video)[0], np.tile(pose, (60, 1, 1)))
    assert repair.undo(video)
    assert np.allclose(load_cache(video)[0], broken)
    assert not repair.undo(video)
