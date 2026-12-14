import pytest

from kinemetra.ingest import ffmpeg as ff


def test_winget_fallback_finds_packages_and_links(tmp_path, monkeypatch):
    monkeypatch.delenv("KINEMETRA_FFMPEG", raising=False)
    monkeypatch.setattr(ff.shutil, "which", lambda n: None)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    with pytest.raises(ff.FFmpegError):
        ff.find_executable("ffprobe")
    bindir = tmp_path / "Microsoft/WinGet/Packages/Gyan.FFmpeg_x/ffmpeg-9.1-full_build/bin"
    bindir.mkdir(parents=True)
    (bindir / "ffprobe.exe").write_text("")
    assert ff.find_executable("ffprobe") == str(bindir / "ffprobe.exe")
    links = tmp_path / "Microsoft/WinGet/Links"
    links.mkdir(parents=True)
    (links / "ffprobe.exe").write_text("")
    assert ff.find_executable("ffprobe") == str(links / "ffprobe.exe")


def test_path_wins_over_fallback(tmp_path, monkeypatch):
    monkeypatch.delenv("KINEMETRA_FFMPEG", raising=False)
    monkeypatch.setattr(ff.shutil, "which", lambda n: "/usr/bin/" + n)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert ff.find_executable("ffmpeg") == "/usr/bin/ffmpeg"
