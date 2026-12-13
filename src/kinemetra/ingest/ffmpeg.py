"""Ricerca degli eseguibili ffmpeg/ffprobe e lancio dei comandi."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


class FFmpegError(RuntimeError):
    """ffmpeg/ffprobe assente o comando fallito."""


def find_executable(name: str) -> str:
    """Trova `ffmpeg` o `ffprobe`.

    Ordine: variabile KINEMETRA_FFMPEG (cartella o eseguibile), poi PATH.
    """
    env = os.environ.get("KINEMETRA_FFMPEG")
    if env:
        p = Path(env)
        if p.is_dir():
            for cand in (p / name, p / f"{name}.exe"):
                if cand.is_file():
                    return str(cand)
        elif p.is_file() and p.stem.lower() == name:
            return str(p)
        elif p.is_file():  # ffmpeg indicato, ffprobe accanto
            for cand in (p.with_name(name), p.with_name(f"{name}.exe")):
                if cand.is_file():
                    return str(cand)
    found = shutil.which(name)
    if found:
        return found
    raise FFmpegError(
        f"{name} non trovato. Installalo e aggiungilo al PATH, oppure imposta "
        "KINEMETRA_FFMPEG con la cartella che contiene ffmpeg e ffprobe "
        "(Windows: `winget install Gyan.FFmpeg`)."
    )


def run(args: list[str]) -> str:
    """Esegue un comando e restituisce stdout; solleva FFmpegError se fallisce."""
    proc = subprocess.run(args, capture_output=True, text=True)
    if proc.returncode != 0:
        tail = proc.stderr.strip().splitlines()[-5:]
        raise FFmpegError(f"{Path(args[0]).name} fallito: " + " | ".join(tail))
    return proc.stdout
