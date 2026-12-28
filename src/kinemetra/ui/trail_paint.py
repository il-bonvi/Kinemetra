"""Scie di anca, spalla e ginocchio (lato vicino): quali punti e come si disegnano.

Lo stesso codice per la vista, il Confronto (sovrapposti e affiancati) e il video esportato. Con le
ripetizioni segnate la scia vale dentro la rep; senza, per tutto il video.
"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF

from kinemetra.pose.skeleton import INDEX
from kinemetra.ui.overlay_style import OverlayStyle

CELL = 1.5      # pixel sullo schermo sotto cui due punti vicini si fondono
PIECE = 8       # segmenti per ogni pezzo di linea
LONG = 600      # punti oltre cui la scia si disegna piu' fine


def trail_span(spans, index: int, n_frames: int) -> tuple[int, int] | None:
    """La rep che contiene il frame (sul confine vale quella che inizia); senza rep, tutto il video."""
    if not spans:
        return 0, n_frames - 1
    return next(((a, b) for a, b in reversed(list(spans)) if a <= index <= b), None)


def video_trails(points: np.ndarray, bad: np.ndarray, side: str, spans, index: int, style: OverlayStyle) -> list:
    """[(punti (m, 2) in pixel del video, non affidabili (m,))] al frame `index`."""
    span = trail_span(spans, index, len(points))
    if style.trail == "off" or span is None or index >= len(points):
        return []
    end = span[1] if style.trail == "full" else index
    out = []
    for joint in style.trail_joints:
        i = INDEX[f"{side[0]}_{joint}"]
        out.append((points[span[0]:end + 1, i, :2], bad[span[0]:end + 1, i]))
    return out


def thin(xy: np.ndarray, bad: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Toglie i punti che sullo schermo cadono dove cade il precedente (stessa cella, stessa affidabilita')."""
    if len(xy) < 3:
        return xy, bad
    cell = np.floor(np.nan_to_num(xy, nan=-1e9) / CELL)
    keep = np.ones(len(xy), bool)
    keep[1:] = (cell[1:] != cell[:-1]).any(axis=1) | (bad[1:] != bad[:-1])
    keep[-1] = True
    return xy[keep], bad[keep]


def _runs(mask: np.ndarray):
    """(inizio, fine esclusa) di ogni tratto di True."""
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return zip(edges[::2], edges[1::2])


def paint_trails(p: QPainter, to_widget, trails, color: QColor) -> None:
    """Linea sottile dal pallino di partenza; punteggiata e tenue dove il punto non e' affidabile.

    `to_widget` e' una trasformazione affine: le coordinate si calcolano in blocco. La linea si disegna
    a pezzi corti, perche' un unico tracciato lungo e semitrasparente blocca l'interfaccia.
    """
    if not trails:
        return
    solid, weak = QColor(color), QColor(color)
    solid.setAlpha(170)
    weak.setAlpha(90)
    o, x1, y1 = to_widget(0.0, 0.0), to_widget(1.0, 0.0), to_widget(0.0, 1.0)
    basis = np.array([[x1.x() - o.x(), x1.y() - o.y()], [y1.x() - o.x(), y1.y() - o.y()]])
    p.setBrush(Qt.BrushStyle.NoBrush)
    for xy, bad in trails:
        width = 1.6 if len(xy) <= LONG else 1.0          # sulle scie lunghe la linea fine costa la meta'
        pts, bad = thin(np.asarray(xy, float) @ basis + (o.x(), o.y()), np.asarray(bad, bool))
        ok = np.isfinite(pts).all(axis=1)
        seen = ok[1:] & ok[:-1]
        unsure = bad[1:] | bad[:-1]
        for mask, pen in ((seen & ~unsure, QPen(solid, width)), (seen & unsure, QPen(weak, 1.0, Qt.PenStyle.DotLine))):
            p.setPen(pen)
            for a, b in _runs(mask):                     # segmenti a..b-1, cioe' punti a..b
                line = [QPointF(x, y) for x, y in pts[a:b + 1].tolist()]
                for k in range(0, len(line) - 1, PIECE):
                    p.drawPolyline(QPolygonF(line[k:k + PIECE + 1]))
        if ok.any():
            p.setPen(QPen(solid, 1.4))
            p.drawEllipse(QPointF(*pts[np.argmax(ok)].tolist()), 4.0, 4.0)
