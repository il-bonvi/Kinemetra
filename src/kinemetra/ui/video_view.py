"""Area che mostra il frame corrente, lo scheletro e i riquadri per scegliere l'atleta."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from kinemetra.ui.angle_overlay import AngleLabel, paint_angles
from kinemetra.ui.hit_test import hit
from kinemetra.ui.overlay_paint import paint_bar, paint_skeleton
from kinemetra.ui.overlay_style import OverlayStyle



class VideoView(QWidget):
    file_dropped = Signal(str)
    image_clicked = Signal(float, float)  # in pixel del video, solo in modalita' scelta
    element_clicked = Signal(str, str, object)  # ("point"|"bone", chiave, posizione sullo schermo)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setMinimumSize(360, 240)
        self._img: QImage | None = None   # immagine mostrata (gia' ridotta alla finestra)
        self._rgb: np.ndarray | None = None  # buffer che sostiene _img
        self._frame: np.ndarray | None = None  # frame originale BGR
        self._w = self._h = 0              # dimensioni del video: le coordinate sono in questi pixel
        self.fast = False                  # in riproduzione: ridimensionamento veloce
        self._skeleton: tuple[np.ndarray, np.ndarray] | None = None  # xy (P,2), non affidabili (P,)
        self._boxes = np.empty((0, 4))
        self._angles: list[AngleLabel] = []
        self.style = OverlayStyle()
        self.view_mode = "video"  # video | black (solo scheletro) | side (originale e scheletro)
        self.picking = False
        self.pick_mode = "athlete"  # chi ha chiesto il clic: athlete, bar o scale
        self._bar: tuple | None = None  # (percorso (n,2), posizione (x,y), diametro, segni)

    def set_frame(self, frame: np.ndarray) -> None:
        """Mostra un frame BGR (altezza x larghezza x 3, uint8)."""
        self._frame = frame
        self._h, self._w = frame.shape[:2]
        self._rebuild()
        self.update()

    def set_fast(self, on: bool) -> None:
        """Riproduzione: ridimensionamento lineare (veloce); in pausa, di qualita' (area)."""
        if on != self.fast:
            self.fast = on
            if not on and self._frame is not None:
                self._rebuild()
                self.update()

    def set_style(self, style: OverlayStyle) -> None:
        self.style = style
        self.update()

    def set_view_mode(self, mode: str) -> None:
        self.view_mode = mode
        if self._frame is not None:
            self._rebuild()
        self.update()

    def _mode(self) -> str:
        """Durante la scelta con il clic serve vedere il video: lo sfondo nero si sospende."""
        return "video" if self.picking and self.view_mode == "black" else self.view_mode

    def _rebuild(self) -> None:
        """Riduce il frame alla dimensione mostrata e lo converte in RGB: il costo dipende dalla
        finestra e non dal video (un frame 4K si disegna come uno Full HD)."""
        import cv2

        frame, w, h = self._frame, self._w, self._h
        dpr = self.devicePixelRatioF()
        area = self.width() / 2 if self._mode() == "side" else self.width()
        k = min(area * dpr / w, self.height() * dpr / h)
        if k < 0.9:
            size = (max(2, int(w * k)), max(2, int(h * k)))
            frame = cv2.resize(frame, size, interpolation=cv2.INTER_LINEAR if self.fast
                               else cv2.INTER_AREA)
        self._rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        ih, iw = self._rgb.shape[:2]
        self._img = QImage(self._rgb.data, iw, ih, self._rgb.strides[0], QImage.Format.Format_RGB888)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._frame is not None:
            self._rebuild()

    def clear(self) -> None:
        self._img = self._skeleton = self._rgb = self._frame = None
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

    def set_bar(self, path: np.ndarray | None, current: tuple[float, float] | None = None,
                diameter: float = 0.0, marks: list[tuple[float, float]] | None = None) -> None:
        """Traiettoria dell'attrezzo (pixel), posizione corrente con cerchio e punti di scala."""
        self._bar = None if path is None and not marks else (path, current, diameter, marks or [])
        self.update()

    def set_picking(self, on: bool, mode: str = "athlete") -> None:
        self.picking = on
        self.pick_mode = mode
        self.setCursor(Qt.CursorShape.CrossCursor if on else Qt.CursorShape.ArrowCursor)
        if not on:
            self._boxes = np.empty((0, 4))
        self.update()

    def _fit(self, x0: float, width: float) -> QRectF:
        scale = min(width / self._w, self.height() / self._h)
        w, h = self._w * scale, self._h * scale
        return QRectF(x0 + (width - w) / 2, (self.height() - h) / 2, w, h)

    def _rects(self) -> tuple[QRectF, QRectF]:
        """(riquadro dell'originale, riquadro dove si disegnano scheletro e angoli)."""
        if self._mode() == "side":
            half = self.width() / 2
            return self._fit(0, half), self._fit(half, half)
        r = self._fit(0, self.width())
        return r, r

    def _to_widget(self, x: float, y: float, r: QRectF) -> QPointF:
        return QPointF(r.left() + x / self._w * r.width(),
                       r.top() + y / self._h * r.height())

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(12, 12, 12))
        if self._img is None:
            p.setPen(QColor(150, 150, 150))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       "Trascina qui un video\noppure Ctrl+O")
            return
        left, r = self._rects()
        mode = self._mode()
        if mode == "black" or mode == "side":
            p.fillRect(r, QColor(self.style.bg_color))
        if mode != "black":
            # l'immagine e' gia' della dimensione mostrata: niente interpolazione se coincide
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,
                            abs(self._img.width() - left.width()) > 2 and not self.fast)
            p.drawImage(left, self._img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for b in self._boxes:
            p.setPen(QPen(QColor(60, 220, 120), 2))
            p.drawRect(QRectF(self._to_widget(b[0], b[1], left), self._to_widget(b[2], b[3], left)))
        if self._bar is not None:
            paint_bar(p, lambda x, y: self._to_widget(x, y, r), *self._bar)
        if self._angles:
            paint_angles(p, self._angles, lambda x, y: self._to_widget(x, y, r), self.style, "under")
        if self._skeleton is not None:
            paint_skeleton(p, lambda x, y: self._to_widget(x, y, r), *self._skeleton, self.style)
        if self._angles:
            paint_angles(p, self._angles, lambda x, y: self._to_widget(x, y, r), self.style)

    def _click_element(self, e) -> None:
        """Clic fuori dalla scelta dell'atleta: se cade su un punto o una linea dello scheletro."""
        if self._skeleton is None:
            return
        r = self._rects()[1]
        xy, bad = self._skeleton
        found = hit(xy, bad, lambda x, y: (lambda q: (q.x(), q.y()))(self._to_widget(x, y, r)),
                    self.style, (e.position().x(), e.position().y()))
        if found:
            self.element_clicked.emit(found[0], found[1], e.globalPosition().toPoint())

    def mousePressEvent(self, e) -> None:
        if self._img is None or e.button() != Qt.MouseButton.LeftButton:
            return
        if not self.picking:
            self._click_element(e)
            return
        left, right = self._rects()
        for r in (left, right) if right != left else (left,):  # in affiancato vale anche il destro
            x = (e.position().x() - r.left()) / r.width() * self._w
            y = (e.position().y() - r.top()) / r.height() * self._h
            if 0 <= x <= self._w and 0 <= y <= self._h:
                self.image_clicked.emit(x, y)
                return

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        urls = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if urls:
            self.file_dropped.emit(urls[0])
