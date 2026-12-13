import pytest

from kinemetra.ingest import ingest, is_working, probe, trim
from kinemetra.ingest.trim import build_trim_command, clip_path, free_clip_path

from conftest import needs_ffmpeg


def test_clip_path_from_original_and_working(tmp_path):
    assert clip_path(tmp_path / "squat.mov", 3).name == "squat_t03.kinemetra.mp4"
    assert clip_path(tmp_path / "squat.kinemetra.mp4", 1).name == "squat_t01.kinemetra.mp4"


def test_free_clip_path_skips_existing(tmp_path):
    src = tmp_path / "a.kinemetra.mp4"
    (tmp_path / "a_t01.kinemetra.mp4").write_bytes(b"x")
    assert free_clip_path(src).name == "a_t02.kinemetra.mp4"


def test_build_trim_command_end_is_inclusive():
    cmd = build_trim_command("ffmpeg", "a.mp4", "b.mp4", 5, 9, "25/1")
    assert "trim=start_frame=5:end_frame=10" in cmd[cmd.index("-vf") + 1]


@needs_ffmpeg
def test_trim_exact_frame_count(cfr_clip):
    work = ingest(cfr_clip).path
    out = trim(work, 5, 14)
    info = probe(out)
    assert out.name == "cfr_t01.kinemetra.mp4" and info.n_frames == 10
    assert info.fps == 25 and not info.is_vfr and is_working(out)


@needs_ffmpeg
def test_trim_single_frame_and_whole(cfr_clip):
    work = ingest(cfr_clip).path
    assert probe(trim(work, 7, 7)).n_frames == 1
    assert probe(trim(work, 0, probe(work).n_frames - 1)).n_frames == 25


@needs_ffmpeg
@pytest.mark.parametrize("start,end", [(-1, 3), (5, 4), (0, 25)])
def test_trim_rejects_bad_range(cfr_clip, start, end):
    with pytest.raises(ValueError):
        trim(ingest(cfr_clip).path, start, end)


@needs_ffmpeg
def test_ingest_of_working_file_is_not_reconverted(cfr_clip):
    work = ingest(cfr_clip).path
    res = ingest(work)
    assert res.path == work and res.reused
    assert not (work.parent / "cfr.kinemetra.kinemetra.mp4").exists()
