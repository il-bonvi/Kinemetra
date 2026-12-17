"""Le correzioni stanno accanto al video: `<video>.corr.json` (la cache del modello resta intatta)."""

from __future__ import annotations

import json
from pathlib import Path

from kinemetra.corrections.store import Corrections


def corrections_path(video: str | Path) -> Path:
    return Path(video).with_suffix(".corr.json")


def save_corrections(video: str | Path, corr: Corrections) -> Path:
    path = corrections_path(video)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(corr.to_dict(), indent=1), encoding="utf-8")
    tmp.replace(path)                      # mai un file a metà se il programma si ferma
    return path


def load_corrections(video: str | Path) -> Corrections | None:
    """Le correzioni salvate, o None se non ce ne sono. ValueError se il file non è valido."""
    path = corrections_path(video)
    if not path.is_file():
        return None
    try:
        return Corrections.from_dict(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError(f"Correzioni non leggibili ({path.name}): {exc}") from exc
