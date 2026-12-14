"""Disegno di scheletro e traiettoria del bilanciere: lo stesso codice per la vista e l'export."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from kinemetra.pose.skeleton import BONES, INDEX

_LEFT, _RIGHT, _CENTER = QColor(80, 170, 255), QColor(255, 170, 60), QColor(235, 235, 235)
BAR_COLOR = QColor(255, 80, 200)
ToWidget = Callable[[float, float], QPointF]


def _bone_color(a: str) -> QColor:
    return _LEFT if a.startswith("l_") else _RIGHT if a.startswith("r_") else _CENTER


SIDES = [("Entrambi i lati", None), ("Solo destro", "right"), ("Solo sinistro", "left")]


def _hidden(name: str, side: str | None) -> bool:
    """Con `side` scelto si nascondono i punti dell'altro lato; quelli centrali restano."""
    return (side == "right" and name.startswith("l_")) or (side == "left" and name.startswith("r_"))


def paint_skeleton(p: QPainter, to_widget: ToWidget, xy: np.ndarray, bad: np.ndarray,
                   side: str | None = None) -> None:
    """Scheletro; `side` = "left" o "right" mostra solo quel lato (piu' i punti centrali)."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    def pt(name: str):
        i = INDEX[name]
        return None if not np.isfinite(xy[i]).all() else (i, to_widget(*xy[i]))

    for a, b in BONES:
        if _hidden(a, side) or _hidden(b, side):
            continue
        pa, pb = pt(a), pt(b)
        if pa and pb:
            c = QColor(_bone_color(a))
            dim = bad[pa[0]] or bad[pb[0]]
            c.setAlpha(80 if dim else 230)
            p.setPen(QPen(c, 2, Qt.PenStyle.DashLine if dim else Qt.PenStyle.SolidLine))
            p.drawLine(pa[1], pb[1])
    for name, i in INDEX.items():
        q = None if _hidden(name, side) else pt(name)
        if q:
            c = QColor(_bone_color(name))
            c.setAlpha(80 if bad[i] else 255)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawEllipse(q[1], 3.5, 3.5)


def paint_bar(p: QPainter, to_widget: ToWidget, path, current, diameter, marks) -> None:
    """Traiettoria (pixel del video), cerchio sulla posizione corrente e punti di scala."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if path is not None:
        p.setPen(QPen(BAR_COLOR, 2))
        prev = None
        for x, y in path:
            if not (np.isfinite(x) and np.isfinite(y)):
                prev = None
                continue
            q = to_widget(x, y)
            if prev is not None:
                p.drawLine(prev, q)
            prev = q
    if current is not None and np.isfinite(current).all():
        c = to_widget(*current)
        k = to_widget(1.0, 0.0).x() - to_widget(0.0, 0.0).x()  # unita' del disegno per pixel video
        rad = max(diameter / 2 * k, 4.0)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(BAR_COLOR, 2))
        p.drawEllipse(c, rad, rad)
        p.drawEllipse(c, 2.5, 2.5)
    p.setPen(QPen(QColor(255, 230, 60), 2))
    pts = [to_widget(x, y) for x, y in marks]
    for q in pts:
        p.drawEllipse(q, 4, 4)
    if len(pts) == 2:
        p.drawLine(pts[0], pts[1])
