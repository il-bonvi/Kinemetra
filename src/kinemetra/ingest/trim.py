"""Taglio di un clip dal video di lavoro, esatto al frame (ricodifica come l'ingest)."""

from __future__ import annotations

import os
from pathlib import Path

from kinemetra.ingest.convert import DEFAULT_CRF, DEFAULT_GOP, WORKING_SUFFIX, is_working
from kinemetra.ingest.ffmpeg import find_executable, run
from kinemetra.ingest.probe import probe


def clip_path(video: str | Path, n: int) -> Path:
    """Percorso del clip numero `n`: `<base>_tNN.kinemetra.mp4` accanto al video."""
    video = Path(video)
    base = video.name[: -len(WORKING_SUFFIX)] if is_working(video) else video.stem
    return video.with_name(f"{base}_t{n:02d}{WORKING_SUFFIX}")


def free_clip_path(video: str | Path) -> Path:
    """Primo `clip_path` non ancora esistente (non sovrascrive mai un taglio precedente)."""
    n = 1
    while clip_path(video, n).exists():
        n += 1
    return clip_path(video, n)


def build_trim_command(ffmpeg: str, src: Path, dst: Path, start: int, end: int,
                       fps_fraction: str, gop: int = DEFAULT_GOP,
                       crf: int = DEFAULT_CRF) -> list[str]:
    """Comando ffmpeg per i frame `start..end` (estremi inclusi), stessa codifica dell'ingest."""
    return [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src),
        "-map", "0:v:0", "-an",
        "-vf", f"trim=start_frame={start}:end_frame={end + 1},setpts=PTS-STARTPTS,"
               f"fps={fps_fraction}",
        "-fps_mode", "cfr",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-g", str(gop), "-keyint_min", str(gop), "-sc_threshold", "0", "-bf", "0",
        "-movflags", "+faststart", "-f", "mp4", str(dst),
    ]


def trim(src: str | Path, start: int, end: int, dst: str | Path | None = None, *,
         gop: int = DEFAULT_GOP, crf: int = DEFAULT_CRF) -> Path:
    """Salva i frame `start..end` (inclusi) di `src` in un nuovo video di lavoro.

    `src` deve essere il video di lavoro (CFR): gli indici sono quelli del player.
    """
    src = Path(src)
    info = probe(src)
    if not 0 <= start <= end < info.n_frames:
        raise ValueError(f"Intervallo non valido: {start}-{end} (il video ha {info.n_frames} frame).")
    dst = Path(dst) if dst else free_clip_path(src)
    if dst.resolve() == src.resolve():
        raise ValueError("Il file di destinazione coincide con il video di partenza.")
    tmp = dst.with_name(dst.name + ".part")
    try:
        run(build_trim_command(find_executable("ffmpeg"), src, tmp, start, end,
                               info.fps_fraction, gop, crf))
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)
    return dst
