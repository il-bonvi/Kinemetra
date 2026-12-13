import json

import numpy as np
import pytest

from kinemetra.io import CacheMeta, load_cache, save_cache
from kinemetra.io.cache import cache_paths
from kinemetra.pose.skeleton import N_POINTS
from kinemetra.tracking.tracker import Track


def _data():
    pts = np.random.default_rng(0).random((4, N_POINTS, 3)).astype(np.float32)
    track = Track(np.random.default_rng(1).random((4, 4)).astype(np.float32),
                  np.array([1, 1, 2, 0], dtype=np.int8), 0)
    meta = CacheMeta(fps=25.0, fps_fraction="25/1", n_frames=4, model="fake", athlete={"start_frame": 0})
    return pts, track, meta


def test_roundtrip(tmp_path):
    video = tmp_path / "a.kinemetra.mp4"
    pts, track, meta = _data()
    save_cache(video, pts, track, meta)
    p2, t2, m2 = load_cache(video)
    assert np.allclose(p2, pts) and np.array_equal(t2.status, track.status)
    assert m2.model == "fake" and m2.skeleton == meta.skeleton


def test_metadata_has_timestamps_and_version(tmp_path):
    video = tmp_path / "a.kinemetra.mp4"
    save_cache(video, *_data())
    d = json.loads(cache_paths(video)[1].read_text())
    assert d["format_version"] == 1 and d["timestamps"] == [0.0, 0.04, 0.08, 0.12]


def test_unsupported_version(tmp_path):
    video = tmp_path / "a.kinemetra.mp4"
    save_cache(video, *_data())
    js = cache_paths(video)[1]
    d = json.loads(js.read_text())
    d["format_version"] = 99
    js.write_text(json.dumps(d))
    with pytest.raises(ValueError):
        load_cache(video)
