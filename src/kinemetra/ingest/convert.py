"""Conversione a H.264 con frame rate costante e GOP corto (scrubbing fluido all'indietro)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from kinemetra.ingest.ffmpeg import find_executable, run
from kinemetra.ingest.probe import VideoInfo, probe

DEFAULT_GOP = 8
DEFAULT_CRF = 18
WORKING_SUFFIX = ".kinemetra.mp4"


@dataclass(frozen=True)
class IngestResult:
    source: VideoInfo
    output: VideoInfo
    path: Path
    reused: bool


def is_working(path: str | Path) -> bool:
    """True se il file e' gia' un video di lavoro (CFR, GOP corto) prodotto da Kinemetra."""
    return Path(path).name.lower().endswith(WORKING_SUFFIX)


def default_output(src: Path) -> Path:
    return src.with_name(f"{src.stem}{WORKING_SUFFIX}")


def build_command(ffmpeg: str, src: Path, dst: Path, fps_fraction: str,
                  gop: int = DEFAULT_GOP, crf: int = DEFAULT_CRF) -> list[str]:
    """Comando ffmpeg: CFR ai fps originali, senza audio, senza B-frame, GOP fisso.

    `fps=` ricampiona sui timestamp reali (i video VFR di iPhone restano allineati nel tempo);
    la rotazione e' applicata automaticamente da ffmpeg.
    """
    return [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src),
        "-map", "0:v:0", "-an",
        "-vf", f"fps={fps_fraction}", "-fps_mode", "cfr",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-g", str(gop), "-keyint_min", str(gop), "-sc_threshold", "0", "-bf", "0",
        "-movflags", "+faststart", "-f", "mp4", str(dst),
    ]


def ingest(src: str | Path, dst: str | Path | None = None, *, gop: int = DEFAULT_GOP,
           crf: int = DEFAULT_CRF, force: bool = False) -> IngestResult:
    """Converte `src` (se serve) e restituisce il video di lavoro.

    Se `dst` esiste ed e' piu' recente di `src`, viene riutilizzato (salvo `force`).
    """
    src = Path(src)
    info = probe(src)
    if dst is None and is_working(src):
        return IngestResult(info, info, src, reused=True)
    dst = Path(dst) if dst else default_output(src)
    if dst.resolve() == src.resolve():
        raise ValueError("Il file di destinazione coincide con l'originale.")
    if dst.is_file() and not force and dst.stat().st_mtime >= src.stat().st_mtime:
        return IngestResult(info, probe(dst), dst, reused=True)
    tmp = dst.with_name(dst.name + ".part")
    try:
        run(build_command(find_executable("ffmpeg"), src, tmp, info.fps_fraction, gop, crf))
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)
    return IngestResult(info, probe(dst), dst, reused=False)
