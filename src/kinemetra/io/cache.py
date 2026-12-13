"""Cache dei punti accanto al video: `.npz` numerico + `.json` di metadati (formato v1)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from kinemetra.pose.skeleton import NAMES
from kinemetra.tracking.tracker import Track

FORMAT_VERSION = 1


@dataclass
class CacheMeta:
    fps: float
    fps_fraction: str
    n_frames: int
    model: str
    view: str = "lateral"
    skeleton: list[str] = field(default_factory=lambda: list(NAMES))
    athlete: dict = field(default_factory=dict)  # es. {"click": [x, y], "start_frame": 0}
    format_version: int = FORMAT_VERSION
    coordinates: str = "pixel del video convertito (.kinemetra.mp4), origine in alto a sinistra"

    def timestamps(self) -> list[float]:
        """Tempo di ogni frame: il video convertito e' a frame rate costante."""
        return [round(i / self.fps, 6) for i in range(self.n_frames)]


def cache_paths(video: str | Path) -> tuple[Path, Path]:
    v = Path(video)
    return v.with_suffix(".npz"), v.with_suffix(".json")


def save_cache(video: str | Path, points: np.ndarray, track: Track, meta: CacheMeta) -> Path:
    npz, js = cache_paths(video)
    np.savez_compressed(npz, points=points.astype(np.float32), boxes=track.boxes.astype(np.float32),
                        status=track.status)
    d = asdict(meta)
    d["timestamps"] = meta.timestamps()
    js.write_text(json.dumps(d, indent=1), encoding="utf-8")
    return npz


def load_cache(video: str | Path) -> tuple[np.ndarray, Track, CacheMeta]:
    npz, js = cache_paths(video)
    d = json.loads(js.read_text(encoding="utf-8"))
    if d.get("format_version") != FORMAT_VERSION:
        raise ValueError(f"Versione della cache non supportata: {d.get('format_version')}")
    d.pop("timestamps", None)
    with np.load(npz) as z:
        points, boxes, status = z["points"], z["boxes"], z["status"]
    start = int(d.get("athlete", {}).get("start_frame", 0))
    return points, Track(boxes, status, start), CacheMeta(**d)
