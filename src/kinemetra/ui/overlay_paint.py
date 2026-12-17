"""Disegno di scheletro e traiettoria del bilanciere: lo stesso codice per la vista e l'export."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from kinemetra.pose.skeleton import BONES, INDEX
from kinemetra.ui.overlay_style import BONE_PART, POINT_PART, OverlayStyle

BAR_COLOR = QColor(255, 80, 200)
ToWidget = Callable[[float, float], QPointF]


def _line(p: QPainter, a, b, color: QColor, width: float, dashed: bool = False) -> None:
    p.setPen(QPen(color, width, Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine,
                  Qt.PenCapStyle.RoundCap))
    p.drawLine(a, b)


def paint_skeleton(p: QPainter, to_widget: ToWidget, xy: np.ndarray, bad: np.ndarray,
                   style: OverlayStyle | None = None) -> None:
    """Scheletro con lo stile scelto: lato, parti, punti incerti, colori, spessori, alone, ombra."""
    st = style or OverlayStyle()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    def pt(name: str):
        i = INDEX[name]
        return None if not np.isfinite(xy[i]).all() else (i, to_widget(*xy[i]))

    for a, b in BONES:
        part = BONE_PART[(a, b)]
        if part not in st.parts or st.hides_side(a) or st.hides_side(b) or st.bone_hidden(a, b):
            continue
        pa, pb = pt(a), pt(b)
        if pa and pb:
            dim = bool(bad[pa[0]] or bad[pb[0]]) and st.uncertain != "normal"
            if dim and st.hides_uncertain(part):
                continue
            far = st.is_far(a) and st.is_far(b)
            if far and st.far_look != "auto":
                dim = False                                  # il lato lontano segue la scelta dell'utente
            faded = far and st.far_look == "faded"
            w = st.width_of(a, b)
            if not dim and not faded:
                if st.shadow:
                    _line(p, pa[1], pb[1], QColor(0, 0, 0, 120), w + 3)
                if st.glow > 0:
                    for mult, al in ((4.5, 0.10), (2.8, 0.18)):
                        g = QColor(*st.bone_rgb(a, b))
                        g.setAlpha(int(255 * min(1.0, st.glow * al * 2)))
                        _line(p, pa[1], pb[1], g, w * mult)
            c = QColor(*st.bone_rgb(a, b))
            c.setAlpha(80 if dim else int(255 * st.line_opacity * (st.far_opacity if faded else 1.0)))
            _line(p, pa[1], pb[1], c, w, dim)
    if not st.show_points:
        return
    for name, i in INDEX.items():
        part = POINT_PART[name]
        if part not in st.parts or st.hides_side(name) or st.point_hidden(name) or (
                name == "hip_center" and not st.show_hip_center):
            continue
        r = st.size_of(name)
        q = pt(name)
        if q:
            dim = bool(bad[i]) and st.uncertain != "normal"
            far = st.is_far(name)
            if far and st.far_look != "auto":
                dim = False
            faded = far and st.far_look == "faded"
            if dim and st.hides_uncertain(part):
                continue
            c = QColor(*st.point_rgb(name))
            if st.glow > 0 and not dim and not faded:
                g = QColor(c)
                g.setAlpha(int(255 * min(1.0, st.glow * 0.3)))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(g)
                p.drawEllipse(q[1], r * 2.4, r * 2.4)
            c.setAlpha(80 if dim else int(255 * (st.far_opacity if faded else 1.0)))
            if st.point_style == "ring":
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(c, max(1.2, r * 0.45)))
                p.drawEllipse(q[1], r, r)
                continue
            border = {"dark": QColor(0, 0, 0, 170), "white": QColor(255, 255, 255, 255)}.get(st.point_style)
            if border is not None and (dim or faded):
                border.setAlpha(60)
            p.setPen(QPen(border, max(1.0, r * 0.35)) if border is not None else Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawEllipse(q[1], r, r)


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
