"""Area che mostra il frame corrente, lo scheletro e i riquadri per scegliere l'atleta."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from kinemetra.pose.skeleton import BONES, INDEX
from kinemetra.ui.angle_overlay import AngleLabel, paint_angles

_LEFT, _RIGHT, _CENTER = QColor(80, 170, 255), QColor(255, 170, 60), QColor(235, 235, 235)


def _bone_color(a: str) -> QColor:
    return _LEFT if a.startswith("l_") else _RIGHT if a.startswith("r_") else _CENTER


class VideoView(QWidget):
    file_dropped = Signal(str)
    image_clicked = Signal(float, float)  # in pixel del video, solo in modalita' scelta

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setMinimumSize(360, 240)
        self._img: QImage | None = None
        self._skeleton: tuple[np.ndarray, np.ndarray] | None = None  # xy (P,2), non affidabili (P,)
        self._boxes = np.empty((0, 4))
        self._angles: list[AngleLabel] = []
        self.picking = False

    def set_frame(self, frame: np.ndarray) -> None:
        """Mostra un frame BGR (altezza x larghezza x 3, uint8)."""
        h, w = frame.shape[:2]
        rgb = np.ascontiguousarray(frame[:, :, ::-1])
        self._img = QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
        self.update()

    def clear(self) -> None:
        self._img = self._skeleton = None
        self._angles = []
        self._boxes = np.empty((0, 4))
        self.update()

    def set_skeleton(self, xy: np.ndarray | None, unreliable: np.ndarray | None = None) -> None:
        self._skeleton = None if xy is None else (xy, unreliable if unreliable is not None
                                                  else np.zeros(len(xy), bool))
        self.update()

    def set_angles(self, labels: list[AngleLabel]) -> None:
        self._angles = labels
        self.update()

    def set_boxes(self, boxes: np.ndarray) -> None:
        self._boxes = np.asarray(boxes, dtype=float).reshape(-1, 4)
        self.update()

    def set_picking(self, on: bool) -> None:
        self.picking = on
        self.setCursor(Qt.CursorShape.CrossCursor if on else Qt.CursorShape.ArrowCursor)
        if not on:
            self._boxes = np.empty((0, 4))
        self.update()

    def _rect(self) -> QRectF:
        scale = min(self.width() / self._img.width(), self.height() / self._img.height())
        w, h = self._img.width() * scale, self._img.height() * scale
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def _to_widget(self, x: float, y: float, r: QRectF) -> QPointF:
        return QPointF(r.left() + x / self._img.width() * r.width(),
                       r.top() + y / self._img.height() * r.height())

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(12, 12, 12))
        if self._img is None:
            p.setPen(QColor(150, 150, 150))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       "Trascina qui un video\noppure Ctrl+O")
            return
        r = self._rect()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(r, self._img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for b in self._boxes:
            p.setPen(QPen(QColor(60, 220, 120), 2))
            p.drawRect(QRectF(self._to_widget(b[0], b[1], r), self._to_widget(b[2], b[3], r)))
        if self._skeleton is not None:
            self._paint_skeleton(p, r, *self._skeleton)
        if self._angles:
            paint_angles(p, self._angles, lambda x, y: self._to_widget(x, y, r))

    def _paint_skeleton(self, p: QPainter, r: QRectF, xy: np.ndarray, bad: np.ndarray) -> None:
        def pt(name: str):
            i = INDEX[name]
            return None if not np.isfinite(xy[i]).all() else (i, self._to_widget(*xy[i], r))

        for a, b in BONES:
            pa, pb = pt(a), pt(b)
            if pa and pb:
                c = QColor(_bone_color(a))
                dim = bad[pa[0]] or bad[pb[0]]
                c.setAlpha(80 if dim else 230)
                p.setPen(QPen(c, 2, Qt.PenStyle.DashLine if dim else Qt.PenStyle.SolidLine))
                p.drawLine(pa[1], pb[1])
        for name, i in INDEX.items():
            q = pt(name)
            if q:
                c = QColor(_bone_color(name))
                c.setAlpha(80 if bad[i] else 255)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(c)
                p.drawEllipse(q[1], 3.5, 3.5)

    def mousePressEvent(self, e) -> None:
        if not (self.picking and self._img is not None and e.button() == Qt.MouseButton.LeftButton):
            return
        r = self._rect()
        x = (e.position().x() - r.left()) / r.width() * self._img.width()
        y = (e.position().y() - r.top()) / r.height() * self._img.height()
        if 0 <= x <= self._img.width() and 0 <= y <= self._img.height():
            self.image_clicked.emit(x, y)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        urls = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if urls:
            self.file_dropped.emit(urls[0])
