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

    Ordine: variabile KINEMETRA_FFMPEG (cartella o eseguibile), PATH, poi (Windows) i punti
    dove winget installa ffmpeg, per i terminali che non hanno ancora il PATH aggiornato.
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
    found = _winget_fallback(name)
    if found:
        return found
    raise FFmpegError(
        f"{name} non trovato. Installalo e aggiungilo al PATH, oppure imposta "
        "KINEMETRA_FFMPEG con la cartella che contiene ffmpeg e ffprobe "
        "(Windows: `winget install Gyan.FFmpeg`)."
    )


def _winget_fallback(name: str) -> str | None:
    """Cerca `name` nelle cartelle di winget (Links e Packages) sotto LOCALAPPDATA."""
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        return None
    winget = Path(base) / "Microsoft" / "WinGet"
    for exe in (f"{name}.exe", name):
        link = winget / "Links" / exe
        if link.is_file():
            return str(link)
    pkgs = winget / "Packages"
    if pkgs.is_dir():
        for cand in sorted(pkgs.glob(f"Gyan.FFmpeg*/**/bin/{name}.exe")):
            return str(cand)
    return None


def run(args: list[str]) -> str:
    """Esegue un comando e restituisce stdout; solleva FFmpegError se fallisce."""
    proc = subprocess.run(args, capture_output=True, text=True)
    if proc.returncode != 0:
        tail = proc.stderr.strip().splitlines()[-5:]
        raise FFmpegError(f"{Path(args[0]).name} fallito: " + " | ".join(tail))
    return proc.stdout
