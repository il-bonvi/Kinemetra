"""Cache dei rilevamenti accanto al video: cambiare oggetto o scala non rifa' il rilevamento."""

from __future__ import annotations

import json
from pathlib import Path

from kinemetra.barbell.base import Detection

VERSION = 1


def cache_path(video: str | Path) -> Path:
    return Path(video).with_suffix(".bar.json")


def save_detections(video: str | Path, per_frame: list[list[Detection]], backend: str) -> Path:
    path = cache_path(video)
    data = {"version": VERSION, "backend": backend,
            "frames": [[[*map(float, d.box), float(d.score), str(d.label)] for d in f] for f in per_frame]}
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def load_detections(video: str | Path, backend: str | None = None):
    """Rilevamenti salvati, oppure None se mancano, non sono leggibili o sono di un altro modello."""
    path = cache_path(video)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("version") != VERSION or (backend and data.get("backend") != backend):
            return None
        return [[Detection((b[0], b[1], b[2], b[3]), float(b[4]), str(b[5])) for b in f]
                for f in data["frames"]]
    except (ValueError, KeyError, IndexError, TypeError, OSError):
        return None
