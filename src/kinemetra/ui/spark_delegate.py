"""Minigrafico dell'andamento di un angolo, disegnato dentro la cella della tabella."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QStyledItemDelegate

SERIES = Qt.ItemDataRole.UserRole + 5       # np.ndarray (n,) con NaN dove manca
COLOR = Qt.ItemDataRole.UserRole + 6        # colore della linea
MAX_POINTS = 80


def reduce(values: np.ndarray, n: int = MAX_POINTS) -> np.ndarray:
    """Al più n campioni (media per blocchi), per non disegnare migliaia di punti."""
    v = np.asarray(values, dtype=float)
    if len(v) <= n:
        return v
    edges = np.linspace(0, len(v), n + 1).astype(int)
    out = np.full(n, np.nan)
    for i in range(n):
        seg = v[edges[i]:max(edges[i + 1], edges[i] + 1)]
        seg = seg[np.isfinite(seg)]
        if len(seg):
            out[i] = seg.mean()
    return out


class SparkDelegate(QStyledItemDelegate):
    def paint(self, painter: QPainter, option, index) -> None:
        super().paint(painter, option, index)
        v = index.data(SERIES)
        if v is None:
            return
        ok = np.isfinite(v)
        if ok.sum() < 2:
            return
        lo, hi = float(np.nanmin(v)), float(np.nanmax(v))
        span = (hi - lo) or 1.0
        r = option.rect.adjusted(6, 6, -6, -6)
        path, pen_up = QPainterPath(), True
        for i, x in enumerate(v):
            if not np.isfinite(x):
                pen_up = True
                continue
            p = QPointF(r.left() + r.width() * i / (len(v) - 1), r.bottom() - r.height() * (x - lo) / span)
            if pen_up:
                path.moveTo(p)
                pen_up = False
            else:
                path.lineTo(p)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(index.data(COLOR) or "#a39b8d"), 1.4))
        painter.drawPath(path)
        painter.restore()
