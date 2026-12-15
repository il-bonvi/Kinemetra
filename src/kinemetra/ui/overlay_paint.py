"""Disegno di scheletro e traiettoria del bilanciere: lo stesso codice per la vista e l'export."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from kinemetra.pose.skeleton import BONES, INDEX
from kinemetra.ui.overlay_style import BONE_PART, PALETTES, POINT_PART, OverlayStyle

BAR_COLOR = QColor(255, 80, 200)
ToWidget = Callable[[float, float], QPointF]


def _color(name: str, palette: str) -> QColor:
    left, right, center = PALETTES.get(palette, PALETTES["Standard"])
    return QColor(*(left if name.startswith("l_") else right if name.startswith("r_") else center))


def paint_skeleton(p: QPainter, to_widget: ToWidget, xy: np.ndarray, bad: np.ndarray,
                   style: OverlayStyle | None = None) -> None:
    """Scheletro con lo stile scelto: lato, parti, punti incerti, colori, spessori."""
    st = style or OverlayStyle()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    def pt(name: str):
        i = INDEX[name]
        return None if not np.isfinite(xy[i]).all() else (i, to_widget(*xy[i]))

    for a, b in BONES:
        part = BONE_PART[(a, b)]
        if part not in st.parts or st.hides_side(a) or st.hides_side(b):
            continue
        pa, pb = pt(a), pt(b)
        if pa and pb:
            dim = bool(bad[pa[0]] or bad[pb[0]]) and st.uncertain != "normal"
            if dim and st.hides_uncertain(part):
                continue
            c = _color(a, st.palette)
            c.setAlpha(80 if dim else 230)
            p.setPen(QPen(c, st.bone_width, Qt.PenStyle.DashLine if dim else Qt.PenStyle.SolidLine))
            p.drawLine(pa[1], pb[1])
    if not st.show_points:
        return
    for name, i in INDEX.items():
        part = POINT_PART[name]
        if part not in st.parts or st.hides_side(name):
            continue
        q = pt(name)
        if q:
            dim = bool(bad[i]) and st.uncertain != "normal"
            if dim and st.hides_uncertain(part):
                continue
            c = _color(name, st.palette)
            c.setAlpha(80 if dim else 255)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawEllipse(q[1], st.point_size, st.point_size)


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
