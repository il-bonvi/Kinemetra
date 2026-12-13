import pytest

from kinemetra.cli import main
from kinemetra.ingest import ingest, probe
from kinemetra.ingest.convert import build_command

from conftest import needs_ffmpeg


def test_build_command_flags():
    cmd = build_command("ffmpeg", "a.mov", "b.mp4", "240/1", gop=8)
    assert "fps=240/1" in cmd and "-an" in cmd and cmd[cmd.index("-g") + 1] == "8"


@needs_ffmpeg
def test_ingest_cfr_keeps_fps_and_frames(cfr_clip):
    res = ingest(cfr_clip)
    assert res.path.name == "cfr.kinemetra.mp4" and not res.reused
    assert res.output.fps == 25 and not res.output.is_vfr and res.output.n_frames == 25


@needs_ffmpeg
def test_ingest_vfr_becomes_cfr(vfr_clip):
    res = ingest(vfr_clip)
    assert res.source.is_vfr and not res.output.is_vfr
    assert res.output.fps == 25
    assert abs(res.output.duration - res.source.duration) < 0.1


@needs_ffmpeg
def test_ingest_reuses_existing(cfr_clip):
    ingest(cfr_clip)
    assert ingest(cfr_clip).reused
    assert not ingest(cfr_clip, force=True).reused


@needs_ffmpeg
def test_ingest_same_path_refused(cfr_clip):
    with pytest.raises(ValueError):
        ingest(cfr_clip, cfr_clip)


@needs_ffmpeg
def test_cli_probe_and_ingest(cfr_clip, capsys):
    assert main(["probe", str(cfr_clip), "--json"]) == 0
    assert '"fps": 25.0' in capsys.readouterr().out
    assert main(["ingest", str(cfr_clip)]) == 0


def test_cli_missing_file(tmp_path, capsys):
    assert main(["probe", str(tmp_path / "no.mp4")]) == 1
    assert "Errore" in capsys.readouterr().err
