import shutil
import subprocess

import pytest

needs_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe non installati",
)


def _make(path, vf):
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
         "-i", "testsrc=size=64x48:rate=25:duration=1", "-vf", vf,
         "-fps_mode", "passthrough", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )
    return path


@pytest.fixture
def cfr_clip(tmp_path):
    return _make(tmp_path / "cfr.mp4", "null")


@pytest.fixture
def vfr_clip(tmp_path):
    # dopo il frame 10 un salto di 0.5 s: intervalli irregolari
    return _make(tmp_path / "vfr.mp4", "setpts='(N/25+if(gte(N,10),0.5,0))/TB'")
