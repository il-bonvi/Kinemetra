from fractions import Fraction

import numpy as np
import pytest

from kinemetra.ingest import FFmpegError, probe
from kinemetra.ingest.probe import analyze_timestamps, parse_probe, snap_fps

from conftest import needs_ffmpeg


def _data(**kw):
    s = {"codec_type": "video", "codec_name": "hevc", "width": 1920, "height": 1080,
         "avg_frame_rate": "30000/1001"}
    s.update(kw)
    return {"streams": [s], "format": {"duration": "1.0"}}


def test_analyze_cfr():
    vfr, fps = analyze_timestamps(np.arange(30) / 30)
    assert not vfr and fps == Fraction(30)


def test_analyze_vfr():
    ts = np.concatenate([np.arange(10) / 25, 0.5 + np.arange(10, 30) / 25])
    vfr, fps = analyze_timestamps(ts)
    assert vfr and fps == Fraction(25)


def test_parse_rotation_swaps_size():
    info = parse_probe(_data(side_data_list=[{"rotation": -90}]), list(np.arange(30) / 29.97))
    assert (info.width, info.height, info.rotation) == (1080, 1920, 270)
    assert info.fps_fraction == "30000/1001" and not info.is_vfr


def test_snap_fps():
    assert snap_fps(29.87) == Fraction(30000, 1001)
    assert snap_fps(59.9) == Fraction(60000, 1001)
    assert snap_fps(35.3) is None


def test_parse_vfr_jittery_snaps_to_standard():
    # tipo WhatsApp: mediana degli intervalli ~35 fps, media ~30 fps
    rng = np.random.default_rng(0)
    dt = np.where(rng.random(3000) < 0.77, 1 / 35.3, 1 / 20.0)
    ts = np.concatenate([[0], np.cumsum(dt)])
    info = parse_probe(_data(avg_frame_rate="0/0"), list(ts))
    assert info.is_vfr and info.fps_fraction in ("30000/1001", "30/1")


def test_parse_no_video_stream():
    with pytest.raises(FFmpegError):
        parse_probe({"streams": []}, [])


@needs_ffmpeg
def test_probe_real_cfr(cfr_clip):
    info = probe(cfr_clip)
    assert (info.width, info.height, info.n_frames) == (64, 48, 25)
    assert info.fps == 25 and not info.is_vfr
    assert info.timestamps[0] == 0


@needs_ffmpeg
def test_probe_real_vfr(vfr_clip):
    assert probe(vfr_clip).is_vfr


def test_probe_missing_file(tmp_path):
    with pytest.raises(FFmpegError):
        probe(tmp_path / "nope.mp4")
