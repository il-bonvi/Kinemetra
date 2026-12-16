"""Errori imprevisti dell'interfaccia: finiscono in un file di registro e nella barra di stato,
invece di sparire nel terminale lasciando l'app a meta' (grafico fermo, angoli che non si vedono)."""

from __future__ import annotations

import sys
import traceback
from datetime import datetime
from pathlib import Path


def log_path() -> Path:
    return Path.home() / ".kinemetra" / "errori.log"


def write_log(text: str) -> Path | None:
    p = log_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(f"\n--- {datetime.now():%Y-%m-%d %H:%M:%S} ---\n{text}")
        return p
    except OSError:
        return None


def install(win) -> None:
    """Da chiamare all'avvio: ogni eccezione non gestita viene registrata e mostrata nella barra di stato."""
    previous = sys.excepthook

    def hook(kind, value, tb) -> None:
        text = "".join(traceback.format_exception(kind, value, tb))
        path = write_log(text)
        try:
            where = f" Dettagli in {path}" if path else ""
            win.statusBar().showMessage(f"Errore interno: {value}.{where}")
        except RuntimeError:       # finestra gia' chiusa
            pass
        previous(kind, value, tb)

    sys.excepthook = hook
