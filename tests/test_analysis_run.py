"""Tracking e posa in un solo passaggio; con una ripresa la posa si rifà solo dal frame del clic."""

import numpy as np

from kinemetra import analysis_run
from kinemetra.analysis_run import run_track_and_pose
from kinemetra.ingest.probe import VideoInfo
from kinemetra.io.cache import load_cache
from kinemetra.pose.skeleton import N_POINTS

N = 12


class Det:
    def detect(self, frame):
        return np.array([[10.0, 10.0, 60.0, 120.0]])


class Backend:
    def __init__(self, name="fake-a"):
        self.name, self.calls = name, []

    def estimate(self, frame, box):
        self.calls.append(int(frame[0, 0, 0]))
        out = np.zeros((N_POINTS, 3), np.float32)
        out[:, 0] = frame[0, 0, 0]
        out[:, 2] = 1.0
        return out


def _setup(monkeypatch, tmp_path):
    decoded = []

    def frames(_path):
        for i in range(N):
            decoded.append(i)
            yield np.full((130, 80, 3), i, np.uint8)

    monkeypatch.setattr(analysis_run, "iter_frames", frames)
    info = VideoInfo(str(tmp_path / "v.kinemetra.mp4"), "h264", 80, 130, 0, 25.0, "25/1", False, N, N / 25.0,
                     tuple(i / 25.0 for i in range(N)))
    return tmp_path / "v.kinemetra.mp4", info, decoded


def test_single_pass_estimates_every_tracked_frame_once(monkeypatch, tmp_path):
    video, info, decoded = _setup(monkeypatch, tmp_path)
    be = Backend()
    run_track_and_pose(video, info, (30, 60), 0, detector=Det(), backend=be)
    assert decoded == list(range(N))                    # il video si legge una volta sola
    assert be.calls == list(range(N))                   # e ogni frame ha la sua posa
    points, track, meta = load_cache(video)
    assert points.shape == (N, N_POINTS, 3) and meta.model == "fake-a"
    assert np.allclose(points[:, 0, 0], np.arange(N)) and track.start == 0


def test_resume_estimates_only_from_click_frame(monkeypatch, tmp_path):
    video, info, _ = _setup(monkeypatch, tmp_path)
    run_track_and_pose(video, info, (30, 60), 0, detector=Det(), backend=Backend())
    video, info, decoded = _setup(monkeypatch, tmp_path)
    be = Backend()
    run_track_and_pose(video, info, (30, 60), 7, detector=Det(), backend=be)
    assert be.calls == list(range(7, N))                # prima del clic restano i punti salvati
    points, track, _ = load_cache(video)
    assert np.allclose(points[:, 0, 0], np.arange(N)) and track.start == 0


def test_resume_with_other_model_redoes_only_the_old_part(monkeypatch, tmp_path):
    video, info, _ = _setup(monkeypatch, tmp_path)
    run_track_and_pose(video, info, (30, 60), 0, detector=Det(), backend=Backend("fake-a"))
    video, info, _ = _setup(monkeypatch, tmp_path)
    be = Backend("fake-b")
    run_track_and_pose(video, info, (30, 60), 5, detector=Det(), backend=be)
    assert sorted(be.calls) == list(range(N))           # niente buchi: il tratto vecchio è rifatto col nuovo modello
    assert load_cache(video)[2].model == "fake-b"
