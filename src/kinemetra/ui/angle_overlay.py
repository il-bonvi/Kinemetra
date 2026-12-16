"""Disegno dei valori e degli archi degli angoli sopra il video."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPen

from kinemetra.ui.overlay_style import OverlayStyle


@dataclass(frozen=True)
class AngleLabel:
    kind: str                 # "joint" | "lines" | "segment" (come nel preset)
    pts: tuple[tuple[float, float], ...]  # punti dell'angolo, in pixel del video
    text: str
    color: str
    unreliable: bool = False
    extension: bool = False   # angolo clinico: l'arco parte dal prolungamento del primo raggio
    value: float | None = None  # angolo interno in gradi (anche oltre 180): l'arco lo segue senza ribaltarsi


def _label(p: QPainter, at: QPointF, text: str, color: QColor, box: bool = True, box_alpha: float = 0.6) -> None:
    fm = QFontMetricsF(p.font())
    w, h = fm.horizontalAdvance(text) + 8, fm.height() + 2
    rect = QRectF(at.x() - w / 2, at.y() - h / 2, w, h)
    if box:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, int(255 * box_alpha)))
        p.drawRoundedRect(rect, 4, 4)
    else:  # senza fondo: ombra scura per restare leggibile
        p.setPen(QColor(0, 0, 0, 200))
        for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            p.drawText(rect.translated(dx, dy), Qt.AlignmentFlag.AlignCenter, text)
    p.setPen(color)
    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)


def _joint(p: QPainter, a: QPointF, v: QPointF, b: QPointF, color: QColor, extension: bool,
           st: OverlayStyle, value: float | None = None) -> QPointF:
    """Arco tra i raggi v->a e v->b; restituisce dove mettere il valore."""
    k = st.angle_scale
    va, vb = (a.x() - v.x(), a.y() - v.y()), (b.x() - v.x(), b.y() - v.y())
    if extension:  # flessione = scostamento dal prolungamento di BA
        va = (-va[0], -va[1])
    la, lb = math.hypot(*va), math.hypot(*vb)
    if la < 1e-6 or lb < 1e-6:
        return v
    r = max(10.0, min(28.0, 0.4 * min(la, lb))) * k * st.arc_radius
    a1, a2 = math.degrees(math.atan2(-va[1], va[0])), math.degrees(math.atan2(-vb[1], vb[0]))
    span = (a2 - a1 + 180) % 360 - 180  # arco corto, con segno (senso antiorario positivo)
    if value is not None and not extension and value > 180:
        span = -math.copysign(value, span)   # oltre l'estensione l'arco continua nello stesso verso
    if st.arc_show:
        rect = QRectF(v.x() - r, v.y() - r, 2 * r, 2 * r)
        if st.arc_fill > 0:
            f = QColor(color)
            f.setAlpha(int(255 * min(1.0, st.arc_fill)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(f)
            p.drawPie(rect, int(a1 * 16), int(span * 16))
        p.setPen(QPen(color, st.arc_width * k, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(rect, int(a1 * 16), int(span * 16))
    mid = math.radians(a1 + span / 2)
    d = r + 16 * k
    return QPointF(v.x() + d * math.cos(mid), v.y() - d * math.sin(mid))


def paint_angles(p: QPainter, labels: list[AngleLabel],
                 to_widget: Callable[[float, float], QPointF], style: OverlayStyle | None = None) -> None:
    """Valori e archi degli angoli. Lo stile decide dimensione, fondo dei valori e aspetto dell'arco."""
    st = style or OverlayStyle()
    scale = st.angle_scale
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    font = p.font()
    size = font.pointSizeF() if font.pointSizeF() > 0 else 9.0
    font.setPointSizeF(max(1.0, size * scale))
    p.setFont(font)
    for lab in labels:
        pts = [to_widget(*xy) for xy in lab.pts]
        c = QColor(lab.color)
        if lab.unreliable:
            c.setAlpha(110)
        if lab.kind == "joint" and len(pts) == 3:
            at = _joint(p, pts[0], pts[1], pts[2], c, lab.extension, st, lab.value)
        elif lab.kind == "segment" and len(pts) == 2:
            at = QPointF((pts[0].x() + pts[1].x()) / 2 + 18 * scale, (pts[0].y() + pts[1].y()) / 2)
        else:  # "lines": valore accanto al primo punto (es. la caviglia)
            at = QPointF(pts[0].x() + 24 * scale, pts[0].y() + 4)
        _label(p, at, lab.text + ("?" if lab.unreliable else ""), c, st.angle_box, st.box_opacity)
