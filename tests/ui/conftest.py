import shutil
import subprocess

import pytest

needs_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe non installati",
)


@pytest.fixture
def clip(tmp_path):
    path = tmp_path / "lift.mp4"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
         "-i", "testsrc=size=160x120:rate=25:duration=2", "-c:v", "libx264",
         "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


@pytest.fixture(autouse=True)
def _no_motion(monkeypatch):
    """Test deterministici: niente animazioni (quelle si provano a parte)."""
    monkeypatch.setenv("KINEMETRA_NO_MOTION", "1")


@pytest.fixture(autouse=True)
def _rep_sbloccate(monkeypatch):
    """I test segnano rep subito: il lucchetto chiuso all'apertura si prova a parte."""
    from kinemetra.ui.rep_controller import RepController

    monkeypatch.setattr(RepController, "LOCKED_BY_DEFAULT", False)
