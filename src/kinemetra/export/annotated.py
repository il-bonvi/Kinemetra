"""Video annotato: stesso disegno della vista (scheletro, angoli, traiettoria), scritto con ffmpeg.

Usa Qt solo per disegnare su un buffer (QImage), senza finestre. Il disegno avviene direttamente
sul frame BGR e i frame passano a ffmpeg dalla pipe: nessun file temporaneo.
"""

from __future__ import annotations

import math
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from kinemetra.ingest.ffmpeg import FFmpegError, find_executable
from kinemetra.ingest.frames import FrameReader
from kinemetra.ui.overlay_style import OverlayStyle, _rgb

REF_HEIGHT = 540.0  # altezza di riferimento della vista: pennelli e testo si scalano da qui
MODES = ("overlay", "black", "side")  # sul video, solo scheletro su nero, originale + scheletro


@dataclass
class ExportOptions:
    mode: str = "overlay"
    start: int = 0
    end: int | None = None            # incluso; None = fino all'ultimo
    max_height: int | None = None     # None = dimensione originale
    skeleton: bool = True
    style: OverlayStyle = field(default_factory=OverlayStyle)  # aspetto di scheletro e angoli
    angles: bool = True
    bar: bool = True
    slow: float = 1.0                 # 0,25 = quattro volte piu' lento
    crf: int = 18


@dataclass
class OverlayData:
    points: np.ndarray | None = None          # (n, P, 2) pixel del video
    unreliable: np.ndarray | None = None      # (n, P)
    labels: Callable[[int], list] | None = None   # frame -> [AngleLabel]
    bar_path: np.ndarray | None = None        # (n, 2)
    bar_size: np.ndarray | None = None        # (n, 3) ellisse del disco, o (n,) diametro in pixel
    bar_spans: list | None = None             # [(inizio, fine)] delle rep; None = tutto il video
    style_for: Callable[[int], OverlayStyle] | None = None  # frame -> aspetto (lato lontano a intervalli)
    side: str = "right"                       # lato vicino, per le scie
    trail_spans: list | None = None           # [(inizio, fine)] delle rep; vuoto = tutto il video


def output_size(w: int, h: int, max_height: int | None) -> tuple[int, int]:
    """Dimensioni (pari, richieste da yuv420p) con altezza massima opzionale."""
    k = 1.0 if not max_height or h <= max_height else max_height / h
    return max(2, int(w * k) // 2 * 2), max(2, int(h * k) // 2 * 2)


def play_rates(fps: float, slow: float) -> tuple[float, float]:
    """(fps in ingresso, fps del file). Rallentare = meno fps di lettura; sotto i 24 fps ogni frame
    si ripete un numero intero di volte, cosi' il file scorre fluido nei lettori comuni."""
    if slow <= 0:
        raise ValueError("Il rallentamento deve essere positivo.")
    rate = fps * slow
    return rate, rate * (math.ceil(30 / rate) if rate < 24 else 1)


def _paint(frame: np.ndarray, i: int, data: OverlayData, opt: ExportOptions,
           vw: int, vh: int, x0: float = 0.0) -> None:
    """Disegna l'overlay del frame `i` sul buffer BGR `frame` (in place)."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QImage, QPainter

    from kinemetra.ui.angle_overlay import paint_angles
    from kinemetra.ui.bar_overlay import bar_shape, paint_bar
    from kinemetra.ui.overlay_paint import paint_skeleton
    from kinemetra.ui.trail_paint import paint_trails, video_trails

    h = frame.shape[0]
    z = max(1.0, h / REF_HEIGHT)           # pennelli e testo come nella vista, ingranditi
    k = h / vh / z                          # pixel del video -> unita' di disegno
    to_w = lambda x, y: QPointF(x0 / z + x * k, y * k)  # noqa: E731
    img = QImage(frame.data, frame.shape[1], h, frame.strides[0], QImage.Format.Format_BGR888)
    p = QPainter(img)
    try:
        p.scale(z, z)
        if opt.bar and data.bar_path is not None:
            spans = data.bar_spans if data.bar_spans is not None else [(0, len(data.bar_path) - 1)]
            span = next((r for r in spans if r[0] <= i <= r[1]), None)
            shape = bar_shape(data.bar_path, data.bar_size, i, span, opt.style)
            if shape is not None:
                path, current, ring, dot = shape
                paint_bar(p, to_w, path, current, ring, style=opt.style, dot=dot)
        if data.points is not None:
            st = data.style_for(i) if data.style_for else opt.style
            paint_trails(p, to_w, video_trails(data.points, data.unreliable, data.side, data.trail_spans, i, opt.style),
                         QColor(*st.line_color(f"{data.side[0]}_knee")))
        labels = data.labels(i) if opt.angles and data.labels is not None else None
        if labels:
            paint_angles(p, labels, to_w, opt.style, "under")
        if opt.skeleton and data.points is not None:
            paint_skeleton(p, to_w, data.points[i], data.unreliable[i],
                           data.style_for(i) if data.style_for else opt.style)
        if labels:
            paint_angles(p, labels, to_w, opt.style)
    finally:
        p.end()


def export_annotated(video: str | Path, out: str | Path, fps: float, n_frames: int, size: tuple[int, int],
                     data: OverlayData, opt: ExportOptions | None = None,
                     progress: Callable[[int, int], None] | None = None) -> Path:
    """Scrive il video annotato in `out` (H.264, stessi fps). `size` = (larghezza, altezza) del video."""
    import cv2

    opt = opt or ExportOptions()
    if opt.mode not in MODES:
        raise ValueError(f"Modo non valido: {opt.mode}")
    vw, vh = size
    start = max(0, opt.start)
    end = n_frames - 1 if opt.end is None else min(opt.end, n_frames - 1)
    if end < start:
        raise ValueError("Intervallo vuoto.")
    w, h = output_size(vw, vh, opt.max_height)
    out_w = w * 2 if opt.mode == "side" else w
    in_rate, out_rate = play_rates(fps, opt.slow)
    out = Path(out)
    cmd = [find_executable("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo",
           "-pix_fmt", "bgr24", "-s", f"{out_w}x{h}", "-r", f"{in_rate:.6f}", "-i", "-", "-an",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", str(opt.crf), "-pix_fmt", "yuv420p",
           "-r", f"{out_rate:.6f}", "-movflags", "+faststart", str(out)]
    reader = FrameReader(video)
    err = tempfile.TemporaryFile()
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=err)
    try:
        total = end - start + 1
        for n, i in enumerate(range(start, end + 1)):
            src = reader.read(i)
            if src is None:
                raise FFmpegError(f"Frame {i} non leggibile.")
            base = cv2.resize(src, (w, h), interpolation=cv2.INTER_AREA) if (w, h) != (vw, vh) else src
            bg = np.array(_rgb(opt.style.bg_color)[::-1], np.uint8)   # BGR
            if opt.mode == "overlay":
                canvas = np.ascontiguousarray(base)
                _paint(canvas, i, data, opt, vw, vh)
            elif opt.mode == "black":
                canvas = np.empty((h, w, 3), np.uint8)
                canvas[:] = bg
                _paint(canvas, i, data, opt, vw, vh)
            else:
                canvas = np.empty((h, out_w, 3), np.uint8)
                canvas[:] = bg
                canvas[:, :w] = base
                _paint(canvas, i, data, opt, vw, vh, x0=w)   # a sinistra resta l'originale
            proc.stdin.write(canvas.tobytes())
            if progress:
                progress(n + 1, total)
        proc.stdin.close()
        if proc.wait() != 0:
            err.seek(0)
            tail = err.read().decode(errors="replace").strip().splitlines()[-3:]
            raise FFmpegError("ffmpeg fallito: " + " | ".join(tail))
    except BrokenPipeError:
        err.seek(0)
        raise FFmpegError("ffmpeg si e' interrotto: " + err.read().decode(errors="replace")[-300:])
    except BaseException:
        proc.kill()
        out.unlink(missing_ok=True)
        raise
    finally:
        reader.close()
        err.close()
    return out
