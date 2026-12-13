import shutil
import subprocess

import numpy as np
import pytest

from kinemetra.cli import main
from kinemetra.ingest import ingest
from kinemetra.io import CacheMeta, save_cache
from kinemetra.pose.skeleton import INDEX, N_POINTS
from kinemetra.tracking.tracker import Track

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg non installato")


@pytest.fixture
def cached_video(tmp_path):
    src = tmp_path / "c.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "testsrc=size=128x96:rate=25:duration=2", "-pix_fmt", "yuv420p", str(src)],
                   check=True)
    res = ingest(src)
    n = res.output.n_frames
    t = np.arange(n) / 25
    pts = np.zeros((n, N_POINTS, 3), dtype=np.float32)
    for s, conf in (("l", 0.4), ("r", 0.9)):  # lato destro vicino
        depth = 30 * (1 - np.cos(2 * np.pi * t / 2)) / 2  # il ginocchio avanza
        pts[:, INDEX[f"{s}_hip"], :2] = np.stack([60 + 0 * t, 20 + depth], 1)
        pts[:, INDEX[f"{s}_knee"], :2] = np.stack([60 + depth, 50 + 0 * t], 1)
        pts[:, INDEX[f"{s}_ankle"], :2] = np.stack([55 + 0 * t, 80 + 0 * t], 1)
        pts[:, INDEX[f"{s}_shoulder"], :2] = np.stack([60 + 0 * t, 0 + depth], 1)
        pts[:, INDEX[f"{s}_heel"], :2] = (50, 85)
        pts[:, INDEX[f"{s}_toe"], :2] = (75, 85)
        for name in ("hip", "knee", "ankle", "shoulder", "heel", "toe"):
            pts[:, INDEX[f"{s}_{name}"], 2] = conf
    pts[:, INDEX["nose"], :2] = (62, -5)
    pts[:, INDEX["nose"], 2] = 0.9
    track = Track(np.tile([0, 0, 128, 96], (n, 1)).astype(np.float32), np.ones(n, dtype=np.int8), 0)
    meta = CacheMeta(fps=res.output.fps, fps_fraction=res.output.fps_fraction, n_frames=n, model="fake")
    save_cache(res.path, pts, track, meta)
    return src, res.path


def test_process_cli(cached_video, capsys):
    src, _ = cached_video
    assert main(["process", str(src)]) == 0
    out = capsys.readouterr().out
    assert "lato vicino: right" in out and "direzione: destra" in out


def test_angles_cli_prints_and_writes_csv(cached_video, capsys):
    src, converted = cached_video
    assert main(["angles", str(src), "--preset", "squat", "--csv"]) == 0
    out = capsys.readouterr().out
    assert "preset squat" in out and "knee" in out and "thigh" in out
    csv = converted.with_suffix(".angles.csv").read_text().splitlines()
    assert csv[0].startswith("frame,time_s,knee") and len(csv) == 51


def test_angles_cli_bad_preset_and_side_both(cached_video, capsys):
    src, _ = cached_video
    assert main(["angles", str(src), "--preset", "boh"]) == 1
    assert "Errore" in capsys.readouterr().err
    assert main(["angles", str(src), "--preset", "lunge", "--side", "both"]) == 0
    assert "knee_l" in capsys.readouterr().out
