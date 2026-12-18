"""Modifica dei punti sul video: si trascina un punto dello scheletro e, al rilascio, si emette la
nuova posizione (in pixel del video). Disegna anche i segni dei punti corretti e lo stato del frame."""

from __future__ import annotations

import math

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen

from kinemetra.pose.skeleton import INDEX, MEASURED
from kinemetra.ui.hit_test import hit

TOL = 14.0                       # distanza (pixel dello schermo) entro cui si afferra un punto
RING = {"corrected": (QColor(255, 170, 40), 9.0, Qt.PenStyle.SolidLine),      # spostato a mano
        "occluded": (QColor(70, 200, 255), 9.0, Qt.PenStyle.DashLine),        # nascosto, a stima
        "interpolated": (QColor(170, 170, 170), 7.0, Qt.PenStyle.DotLine)}    # calcolato tra due frame


class PointEditor(QObject):
    moved = Signal(str, float, float)   # nome del punto, x, y (pixel del video), al rilascio
    selected = Signal(str)              # punto scelto con il clic ("" = nessuno)

    def __init__(self, view) -> None:
        super().__init__(view)
        self.view = view
        self.enabled = False
        self.name = ""                                   # punto scelto
        self.marks: dict[str, str] = {}                  # punto -> "corrected" | "occluded" | "interpolated"
        self.badge: tuple[str, QColor] | None = None     # scritta e colore dello stato del frame
        self._drag: tuple[str, int, QPointF] | None = None   # (nome, indice, posizione di partenza)
        self._moved = False

    # --- stato -------------------------------------------------------------------------
    def set_enabled(self, on: bool) -> None:
        self.enabled = on
        self._drag = None
        if not self.view.picking:
            self.view.setCursor(Qt.CursorShape.CrossCursor if on else Qt.CursorShape.ArrowCursor)
        self.view.update()

    def set_selected(self, name: str) -> None:
        self.name = name
        self.view.update()

    def set_marks(self, marks: dict[str, str], badge: tuple[str, QColor] | None) -> None:
        self.marks, self.badge = marks, badge
        self.view.update()

    # --- mouse (restituiscono True se l'evento è stato usato) --------------------------
    def _to_video(self, pos: QPointF) -> tuple[float, float]:
        r = self.view._rects()[1]
        x = (pos.x() - r.left()) / r.width() * self.view._w
        y = (pos.y() - r.top()) / r.height() * self.view._h
        return min(max(x, 0.0), self.view._w), min(max(y, 0.0), self.view._h)

    def press(self, e) -> bool:
        if not (self.enabled and not self.view.picking and e.button() == Qt.MouseButton.LeftButton
                and self.view._skeleton is not None):
            return False
        v = self.view
        xy, bad = v._skeleton
        r = v._rects()[1]
        found = hit(xy, bad, lambda x, y: (lambda q: (q.x(), q.y()))(v._to_widget(x, y, r)),
                    v.style, (e.position().x(), e.position().y()), tol=TOL)
        if found and found[0] == "point" and found[1] in MEASURED:
            self.name = found[1]
            self._drag, self._moved = (self.name, INDEX[self.name], e.position()), False
            v._skeleton = (xy.copy(), bad)               # si trascina una copia: l'analisi non cambia
        else:
            self.name = ""
        self.selected.emit(self.name)
        v.update()
        return True

    def move(self, e) -> bool:
        if self._drag is None:
            return False
        name, i, start = self._drag
        if math.hypot(e.position().x() - start.x(), e.position().y() - start.y()) > 1.5:
            self._moved = True
        if self._moved:
            self.view._skeleton[0][i] = self._to_video(e.position())
            self.view.update()
        return True

    def release(self, e) -> bool:
        if self._drag is None or e.button() != Qt.MouseButton.LeftButton:
            return False
        name, i, _start = self._drag
        self._drag = None
        if self._moved:
            x, y = (float(v) for v in self.view._skeleton[0][i])
            self.moved.emit(name, x, y)
        self.view.update()
        return True

    # --- disegno -----------------------------------------------------------------------
    def paint(self, p: QPainter, to_widget, pane: QRectF) -> None:
        if not self.enabled or self.view._skeleton is None:
            return
        xy = self.view._skeleton[0]
        for name, kind in self.marks.items():
            color, radius, style = RING[kind]
            self._ring(p, to_widget(*xy[INDEX[name]]), radius, color, style)
        if self.name:
            self._ring(p, to_widget(*xy[INDEX[self.name]]), 13.0, QColor(255, 255, 255), Qt.PenStyle.SolidLine)
        if self.badge is not None:
            text, color = self.badge
            p.setClipping(False)
            p.setPen(QPen(color, 3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(pane.adjusted(1.5, 1.5, -1.5, -1.5))
            box = QRectF(pane.right() - p.fontMetrics().horizontalAdvance(text) - 24, pane.top() + 8,
                         p.fontMetrics().horizontalAdvance(text) + 16, 22)
            p.fillRect(box, QColor(0, 0, 0, 170))
            p.setPen(color)
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    @staticmethod
    def _ring(p: QPainter, c: QPointF, radius: float, color: QColor, style: Qt.PenStyle) -> None:
        if not (c.x() == c.x() and c.y() == c.y()):          # punto assente (NaN)
            return
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 200), 4))
        p.drawEllipse(c, radius, radius)
        pen = QPen(color, 2)
        pen.setStyle(style)
        p.setPen(pen)
        p.drawEllipse(c, radius, radius)
