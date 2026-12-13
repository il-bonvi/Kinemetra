"""Probe di un video con ffprobe: metadati e timestamp reali dei frame."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np

from kinemetra.ingest.ffmpeg import FFmpegError, find_executable, run

# Un frame e' "irregolare" se il suo intervallo devia di oltre il 25% dalla mediana;
# il video e' VFR se almeno il 2% degli intervalli e' irregolare.
_VFR_DEVIATION = 0.25
_VFR_FRACTION = 0.02


_STANDARD_FPS = [Fraction(n, d) for n, d in (
    (24000, 1001), (24, 1), (25, 1), (30000, 1001), (30, 1), (48, 1), (50, 1),
    (60000, 1001), (60, 1), (100, 1), (120000, 1001), (120, 1), (240000, 1001), (240, 1),
)]
_SNAP_TOLERANCE = 0.015


def snap_fps(rate: float) -> Fraction | None:
    """Frame rate standard piu' vicino a `rate` (entro l'1,5%), o None."""
    if rate <= 0:
        return None
    best = min(_STANDARD_FPS, key=lambda f: abs(float(f) - rate))
    return best if abs(float(best) - rate) / rate <= _SNAP_TOLERANCE else None


def nominal_fps_vfr(ts: np.ndarray, fps_median: Fraction) -> Fraction:
    """Frame rate nominale di un video VFR: valore standard vicino alla mediana,
    altrimenti alla media (frame/durata), altrimenti la mediana arrotondata."""
    snapped = snap_fps(float(fps_median))
    if snapped:
        return snapped
    mean = (len(ts) - 1) / float(ts[-1] - ts[0])
    return snap_fps(mean) or Fraction(round(float(fps_median)))


@dataclass(frozen=True)
class VideoInfo:
    path: str
    codec: str
    width: int  # dimensioni a video, rotazione applicata
    height: int
    rotation: int  # gradi: 0, 90, 180, 270
    fps: float  # frame rate nominale (usato per la conversione a CFR)
    fps_fraction: str  # es. "30000/1001"
    is_vfr: bool
    n_frames: int
    duration: float  # secondi
    timestamps: tuple[float, ...]  # tempo reale di ogni frame (s)

    def to_dict(self, with_timestamps: bool = False) -> dict:
        d = asdict(self)
        if not with_timestamps:
            d.pop("timestamps")
        return d


def _fraction(text: str | None) -> Fraction:
    try:
        f = Fraction(text or "0")
    except (ValueError, ZeroDivisionError):
        return Fraction(0)
    return f if f > 0 else Fraction(0)


def _rotation(stream: dict) -> int:
    rot = None
    for sd in stream.get("side_data_list", []):
        if "rotation" in sd:
            rot = sd["rotation"]
    if rot is None:
        rot = stream.get("tags", {}).get("rotate", 0)
    try:
        return int(round(float(rot))) % 360 if int(round(float(rot))) % 90 == 0 else 0
    except (TypeError, ValueError):
        return 0


def analyze_timestamps(ts: np.ndarray) -> tuple[bool, Fraction]:
    """Da tempi dei frame ordinati: (is_vfr, fps nominale dalla mediana degli intervalli)."""
    if len(ts) < 2:
        return False, Fraction(0)
    dt = np.diff(ts)
    dt = dt[dt > 0]
    if len(dt) == 0:
        return False, Fraction(0)
    med = float(np.median(dt))
    irregular = np.abs(dt / med - 1.0) > _VFR_DEVIATION
    is_vfr = bool(irregular.mean() >= _VFR_FRACTION)
    return is_vfr, Fraction(1 / med).limit_denominator(1001)


def parse_probe(data: dict, timestamps: list[float], path: str = "") -> VideoInfo:
    """Costruisce VideoInfo dal JSON di ffprobe e dai tempi dei pacchetti (puro, testabile)."""
    streams = [s for s in data.get("streams", []) if s.get("codec_type") == "video"]
    if not streams:
        raise FFmpegError("Nessuno stream video nel file.")
    s = streams[0]
    ts = np.sort(np.asarray(timestamps, dtype=float))
    is_vfr, fps_med = analyze_timestamps(ts)
    avg = _fraction(s.get("avg_frame_rate"))
    if is_vfr:
        fps = nominal_fps_vfr(ts, fps_med)
    else:
        fps = avg if avg else fps_med
    if fps == 0:
        raise FFmpegError("Impossibile determinare il frame rate.")
    rot = _rotation(s)
    w, h = int(s["width"]), int(s["height"])
    if rot in (90, 270):
        w, h = h, w
    n = len(ts) or int(s.get("nb_frames") or 0)
    dur = float(data.get("format", {}).get("duration") or s.get("duration") or 0)
    if len(ts) >= 2:
        dur = float(ts[-1] - ts[0] + 1 / float(fps))
    return VideoInfo(
        path=path, codec=s.get("codec_name", "?"), width=w, height=h, rotation=rot,
        fps=float(fps), fps_fraction=f"{fps.numerator}/{fps.denominator}",
        is_vfr=is_vfr, n_frames=n, duration=dur,
        timestamps=tuple(float(t - ts[0]) for t in ts) if len(ts) else (),
    )


def probe(path: str | Path) -> VideoInfo:
    path = Path(path)
    if not path.is_file():
        raise FFmpegError(f"File non trovato: {path}")
    ffprobe = find_executable("ffprobe")
    data = json.loads(run([
        ffprobe, "-v", "error", "-select_streams", "v:0", "-show_streams",
        "-show_format", "-of", "json", str(path),
    ]))
    out = run([
        ffprobe, "-v", "error", "-select_streams", "v:0",
        "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(path),
    ])
    ts = []
    for line in out.splitlines():
        try:
            ts.append(float(line.strip().rstrip(",")))
        except ValueError:
            continue  # "N/A" o righe vuote
    return parse_probe(data, ts, str(path))
