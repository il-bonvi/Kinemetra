"""Scheletri sovrapposti su fondo scuro, con la stessa scala e l'origine sulla caviglia."""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from kinemetra.pose.skeleton import BONES, INDEX
from kinemetra.ui.bar_overlay import paint_bar
from kinemetra.ui.hit_test import hit
from kinemetra.ui.overlay_style import BONE_PART, POINT_PART, OverlayStyle
from kinemetra.ui.trail_paint import paint_trails

MARGIN = 28
NAMES = {i: n for n, i in INDEX.items()}


@dataclass
class Pose:
    xy: np.ndarray      # (P, 2) pixel rispetto alla caviglia
    bad: np.ndarray     # (P,)
    color: str
    side: str           # lato vicino: "left" | "right"
    style: OverlayStyle = OverlayStyle()    # parti, linee e punti tolti
    bar: tuple | None = None                # (percorso, disco, ellisse, punta) nelle stesse coordinate
    trails: tuple | list = ()               # scie: [(punti (m, 2), non affidabili (m,))]


def bones_for(side: str, both: bool) -> list[tuple[int, int]]:
    """Segmenti da disegnare: tutti, o solo quelli del lato vicino (piu' la testa)."""
    far = "r_" if side == "left" else "l_"
    out = []
    for a, b in BONES:
        if both or not (a.startswith(far) or b.startswith(far)):
            out.append((INDEX[a], INDEX[b]))
    if not both:
        out.append((INDEX["neck"], INDEX[f"{side[0]}_shoulder"]))   # collega la testa al busto
    return out


def visible(pose: Pose, both: bool) -> tuple[list[tuple[int, int]], list[int]]:
    """Segmenti e punti da disegnare, tolti quelli che l'utente ha nascosto."""
    st, bones, points = pose.style, [], set()
    for i, j in bones_for(pose.side, both):
        a, b = NAMES[i], NAMES[j]
        points |= {i, j}
        part = BONE_PART.get((a, b))                 # None: il raccordo testa-busto
        parts = {part} if part else {"head", "torso"}
        if parts <= st.parts and not st.bone_hidden(a, b):
            bones.append((i, j))
    keep = [i for i in sorted(points) if POINT_PART[NAMES[i]] in st.parts and not st.point_hidden(NAMES[i])
            and (NAMES[i] != "hip_center" or st.show_hip_center) and st.show_points]
    return bones, keep


class SkeletonCanvas(QWidget):
    clicked = Signal(list, object)      # [(indice posa, "point"|"bone", chiave)], posizione sullo schermo

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(240)
        self.poses: list[Pose] = []
        self.both = False
        self._box = (-100.0, 100.0, -200.0, 20.0)
        self._zoom, self._pan = 1.0, QPointF()
        self._drag: QPointF | None = None
        self._press: QPointF | None = None
        self.setToolTip("Clic su una linea o un punto: nascondi\nRotella: ingrandisci · trascina: sposta · doppio clic: tutto")

    def set_box(self, box: tuple[float, float, float, float]) -> None:
        self._box = box
        self.reset_view()

    def set_poses(self, poses: list[Pose]) -> None:
        self.poses = poses
        self.update()

    def reset_view(self) -> None:
        self._zoom, self._pan = 1.0, QPointF()
        self.update()

    def map(self, x: float, y: float) -> QPointF:
        x0, x1, y0, y1 = self._box
        scale = min((self.width() - 2 * MARGIN) / max(x1 - x0, 1.0),
                    (self.height() - 2 * MARGIN) / max(y1 - y0, 1.0)) * self._zoom
        return QPointF(self.width() / 2 + (x - (x0 + x1) / 2) * scale + self._pan.x(),
                       self.height() / 2 + (y - (y0 + y1) / 2) * scale + self._pan.y())

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(12, 12, 12))
        origin = self.map(0, 0)                                  # riferimenti: suolo e verticale
        p.setPen(QPen(QColor(120, 120, 120, 90), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(0, origin.y()), QPointF(self.width(), origin.y()))
        p.drawLine(QPointF(origin.x(), 0), QPointF(origin.x(), self.height()))
        for pose in self.poses:                                  # sotto gli scheletri
            if pose.bar is not None:
                path, current, ring, dot = pose.bar
                paint_bar(p, self.map, path, current, ring, style=pose.style, dot=dot)
        for pose in self.poses:
            paint_trails(p, self.map, pose.trails, QColor(pose.color))
        for pose in self.poses:
            self._paint(p, pose)

    def _paint(self, p: QPainter, pose: Pose) -> None:
        color = QColor(pose.color)
        color.setAlpha(225)                                       # dove coincidono si vedono entrambi
        ok = np.isfinite(pose.xy).all(axis=1)
        bones, points = visible(pose, self.both)
        for i, j in bones:
            if not (ok[i] and ok[j]):
                continue
            weak = pose.bad[i] or pose.bad[j]
            p.setPen(QPen(color, 1.5 if weak else 3, Qt.PenStyle.DotLine if weak else Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap))
            p.drawLine(self.map(*pose.xy[i]), self.map(*pose.xy[j]))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        for i in points:
            if ok[i]:
                p.drawEllipse(self.map(*pose.xy[i]), 3.5, 3.5)

    def hits(self, pos: QPointF) -> list[tuple[int, str, str]]:
        """Per ogni scheletro, il punto o la linea sotto `pos`."""
        def to_widget(x: float, y: float) -> tuple[float, float]:
            q = self.map(x, y)
            return q.x(), q.y()

        out = []
        for n, pose in enumerate(self.poses):
            style = replace(pose.style, side=None if self.both else pose.side)
            found = hit(pose.xy, pose.bad, to_widget, style, (pos.x(), pos.y()))
            if found:
                out.append((n, *found))
        return out

    # --- zoom ------------------------------------------------------------------------------
    def wheelEvent(self, e) -> None:
        old = self._zoom
        self._zoom = max(1.0, min(12.0, old * (1.25 if e.angleDelta().y() > 0 else 0.8)))
        centre = QPointF(self.width() / 2, self.height() / 2)
        rel = e.position() - centre - self._pan                   # il punto sotto il mouse resta fermo
        self._pan = self._pan - rel * (self._zoom / old - 1) if self._zoom > 1 else QPointF()
        self.update()

    def mousePressEvent(self, e) -> None:
        self._drag = self._press = e.position()

    def mouseMoveEvent(self, e) -> None:
        if self._drag is not None:
            self._pan += e.position() - self._drag
            self._drag = e.position()
            self.update()

    def mouseReleaseEvent(self, e) -> None:
        self._drag = None
        press, self._press = self._press, None
        if press is not None and (e.position() - press).manhattanLength() < 4:       # clic, non trascinamento
            found = self.hits(e.position())
            if found:
                self.clicked.emit(found, e.globalPosition().toPoint())

    def mouseDoubleClickEvent(self, _e) -> None:
        self.reset_view()
