import shutil
import subprocess

import numpy as np
import pytest

pytest.importorskip("cv2")
pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg non installato")

from kinemetra.ingest import ingest, probe  # noqa: E402
from kinemetra.ingest.frames import iter_frames, read_frame  # noqa: E402
from kinemetra.tracking import track_athlete  # noqa: E402
from kinemetra.tracking.debug import write_debug_video  # noqa: E402


@pytest.fixture
def clip(tmp_path):
    p = tmp_path / "c.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "testsrc=size=128x96:rate=25:duration=1", "-pix_fmt", "yuv420p", str(p)],
                   check=True)
    return ingest(p).path


class FixedDetector:
    def detect(self, frame):
        return np.array([[20, 10, 60, 90]], dtype=float)


def test_frame_count_matches_probe(clip):
    assert sum(1 for _ in iter_frames(clip)) == probe(clip).n_frames
    assert read_frame(clip, 3).shape == (96, 128, 3)
    with pytest.raises(ValueError):
        read_frame(clip, 999)


def test_debug_video_written(clip, tmp_path):
    tr = track_athlete(iter_frames(clip), FixedDetector(), (40, 50))
    out = tmp_path / "dbg.mp4"
    write_debug_video(clip, tr, out, 25)
    assert out.stat().st_size > 0
