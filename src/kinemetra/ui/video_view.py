"""Area che mostra il frame corrente, lo scheletro e i riquadri per scegliere l'atleta."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from kinemetra.ui.angle_overlay import AngleLabel, paint_angles
from kinemetra.ui.bar_overlay import paint_bar
from kinemetra.ui.disc_editor import DiscEditor
from kinemetra.ui.hit_test import hit
from kinemetra.ui.overlay_paint import paint_skeleton
from kinemetra.ui.overlay_style import OverlayStyle
from kinemetra.ui.point_edit import PointEditor
from kinemetra.ui.trail_paint import paint_trails
from kinemetra.ui.turn_marks import paint_turns, turn_at
from kinemetra.ui.zoom import ZoomState


class VideoView(QWidget):
    file_dropped = Signal(str)
    image_clicked = Signal(float, float)  # in pixel del video, solo in modalita' scelta
    element_clicked = Signal(str, str, object)  # ("point"|"bone", chiave, posizione sullo schermo)
    resized = Signal()
    turn_clicked = Signal(int)                  # clic su un punto di inversione: il suo frame
    zoom_changed = Signal(float)                # 1.0 = video intero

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
        self._bar: tuple | None = None  # (percorso (n,2), posizione (x,y), ellisse, segni, punta)
        self._trails: tuple = ([], None)  # (scie, colore)
        self._turns: list = []             # (x, y, scritta, frame) delle inversioni da mostrare
        self._zs = ZoomState()
        self.editor = PointEditor(self)    # correzione dei punti trascinandoli (scheda Correggi)
        self.discs = DiscEditor(self)
        self._region = (0, 0, 0, 0)        # parte del video (pixel) che `_img` contiene
        self._drag: QPointF | None = None  # trascinamento del video (tasto centrale o destro)

    def set_frame(self, frame: np.ndarray) -> None:
        """Mostra un frame BGR (altezza x larghezza x 3, uint8)."""
        self._frame = frame
        size = frame.shape[:2]
        if size != (self._h, self._w):
            self._h, self._w = size
            self._zs.reset(self._w, self._h)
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
        """Prepara l'immagine mostrata: la parte visibile del frame, ridotta alla dimensione sullo
        schermo e in BGRA. Il costo dipende dalla finestra e non dal video (un frame 4K si disegna
        come uno Full HD); con lo zoom si ritaglia, quindi il dettaglio resta quello del video."""
        import cv2

        frame, w, h = self._frame, self._w, self._h
        pane, base = (self._pane_w(), float(self.height())), self._base()
        self._zs.clamp(base, (w, h), pane)
        x0, y0, x1, y1 = self._zs.region(base, (w, h), pane)
        box = (int(math.floor(x0)), int(math.floor(y0)), min(w, int(math.ceil(x1))), min(h, int(math.ceil(y1))))
        if box[2] <= box[0] or box[3] <= box[1]:
            box = (0, 0, w, h)
        self._region = box
        if box != (0, 0, w, h):
            frame = frame[box[1]:box[3], box[0]:box[2]]
        k = base * self._zs.zoom * self.devicePixelRatioF()
        if k < 0.9:
            size = (max(2, int((box[2] - box[0]) * k)), max(2, int((box[3] - box[1]) * k)))
            frame = cv2.resize(frame, size, interpolation=cv2.INTER_LINEAR if self.fast
                               else cv2.INTER_AREA)
        self._rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2BGRA)     # il formato dello schermo: si copia senza convertire
        ih, iw = self._rgb.shape[:2]
        self._img = QImage(self._rgb.data, iw, ih, self._rgb.strides[0], QImage.Format.Format_RGB32)

    # --- zoom --------------------------------------------------------------------------
    @property
    def zoom(self) -> float:
        return self._zs.zoom

    def _pane_w(self) -> float:
        return self.width() / 2 if self._mode() == "side" else float(self.width())

    def _base(self) -> float:
        """Scala che fa entrare tutto il video nel riquadro (zoom 1)."""
        return min(self._pane_w() / self._w, self.height() / self._h) if self._w else 1.0

    def _refresh(self) -> None:
        self._rebuild()
        self.update()
        self.zoom_changed.emit(self._zs.zoom)

    def zoom_by(self, factor: float, pos: QPointF | None = None) -> None:
        """Ingrandisce (>1) o riduce (<1) tenendo fermo il punto sotto `pos` (default: il centro)."""
        if self._img is None:
            return
        pos = pos if pos is not None else QPointF(self.width() / 2, self.height() / 2)
        x0 = self.width() / 2 if self._mode() == "side" and pos.x() >= self.width() / 2 else 0.0
        pane = (self._pane_w(), float(self.height()))
        offset = (pos.x() - x0 - pane[0] / 2, pos.y() - pane[1] / 2)
        if self._zs.zoom_at(factor, offset, self._base(), (self._w, self._h), pane):
            self._refresh()

    def reset_zoom(self) -> None:
        """Torna al video intero."""
        changed = self._zs.zoom != 1.0
        self._zs.reset(self._w, self._h)
        if self._frame is not None and changed:
            self._refresh()

    def pan_by(self, dx: float, dy: float) -> None:
        """Sposta il video di (dx, dy) pixel dello schermo (solo se ingrandito)."""
        if self._img is None or self._zs.zoom <= 1.0:
            return
        self._zs.pan(dx, dy, self._base(), (self._w, self._h), (self._pane_w(), float(self.height())))
        self._rebuild()
        self.update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.resized.emit()
        if self._frame is not None:
            self._rebuild()

    def clear(self) -> None:
        self._img = self._skeleton = self._rgb = self._frame = None
        self._zs.reset(self._w, self._h)
        self._angles = []
        self._trails = ([], None)
        self._turns = []
        self._boxes = np.empty((0, 4))
        self.update()

    def set_skeleton(self, xy: np.ndarray | None, unreliable: np.ndarray | None = None) -> None:
        self._skeleton = None if xy is None else (xy, unreliable if unreliable is not None
                                                  else np.zeros(len(xy), bool))
        self.update()

    def set_trails(self, trails: list, color: QColor | None = None) -> None:
        """Scie delle articolazioni (pixel del video), vedi `trail_paint`."""
        self._trails = (trails, color)
        self.update()

    def set_turns(self, turns: list) -> None:
        if turns != self._turns:
            self._turns = turns
            self.update()

    def set_angles(self, labels: list[AngleLabel]) -> None:
        self._angles = labels
        self.update()

    def set_boxes(self, boxes: np.ndarray) -> None:
        self._boxes = np.asarray(boxes, dtype=float).reshape(-1, 4)
        self.update()

    def set_bar(self, path: np.ndarray | None, current: tuple[float, float] | None = None,
                ring=0.0, marks: list[tuple[float, float]] | None = None,
                dot: tuple[float, float] | None = None) -> None:
        """Traiettoria dell'attrezzo (pixel), posizione corrente con cerchio, punti di scala e punta."""
        empty = path is None and current is None and dot is None and not marks
        self._bar = None if empty else (path, current, ring, marks or [], dot)
        self.update()

    def idle_cursor(self) -> Qt.CursorShape:
        """Mirino quando un clic serve a qualcosa (scelta, punti, dischi), altrimenti freccia."""
        busy = self.picking or self.editor.enabled or self.discs.enabled
        return Qt.CursorShape.CrossCursor if busy else Qt.CursorShape.ArrowCursor

    def set_picking(self, on: bool, mode: str = "athlete") -> None:
        self.picking = on
        self.pick_mode = mode
        self.setCursor(self.idle_cursor())
        if not on:
            self._boxes = np.empty((0, 4))
        self.update()

    def _fit(self, x0: float, width: float) -> QRectF:
        scale = min(width / self._w, self.height() / self._h) * self._zs.zoom
        return QRectF(x0 + width / 2 - self._zs.cx * scale, self.height() / 2 - self._zs.cy * scale,
                      self._w * scale, self._h * scale)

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
        W, H = self.width(), self.height()
        # ogni riquadro disegna solo dentro di sé: con lo zoom il video esce dal suo riquadro
        lp = QRectF(0, 0, W / 2 if mode == "side" else W, H)
        rp = QRectF(W / 2, 0, W / 2, H) if mode == "side" else lp
        p.setClipRect(rp)
        if mode == "black" or mode == "side":
            p.fillRect(r, QColor(self.style.bg_color))
        p.setClipRect(lp)
        if mode != "black":
            x0, y0, x1, y1 = self._region
            target = QRectF(self._to_widget(x0, y0, left), self._to_widget(x1, y1, left))
            # l'immagine e' gia' della dimensione mostrata: niente interpolazione se coincide
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,
                            abs(self._img.width() - target.width()) > 2 and not self.fast)
            p.drawImage(target, self._img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for b in self._boxes:
            p.setPen(QPen(QColor(60, 220, 120), 2))
            p.drawRect(QRectF(self._to_widget(b[0], b[1], left), self._to_widget(b[2], b[3], left)))
        p.setClipRect(rp)
        if self._bar is not None:
            path, current, ring, marks, dot = self._bar
            paint_bar(p, lambda x, y: self._to_widget(x, y, r), path, current, ring, marks, self.style, dot)
        if self._trails[0]:
            paint_trails(p, lambda x, y: self._to_widget(x, y, r), *self._trails)
        if self._angles:
            paint_angles(p, self._angles, lambda x, y: self._to_widget(x, y, r), self.style, "under")
        if self._skeleton is not None:
            paint_skeleton(p, lambda x, y: self._to_widget(x, y, r), *self._skeleton, self.style)
        if self._angles:
            paint_angles(p, self._angles, lambda x, y: self._to_widget(x, y, r), self.style)
        paint_turns(p, lambda x, y: self._to_widget(x, y, r), self._turns)
        self.editor.paint(p, lambda x, y: self._to_widget(x, y, r), rp)
        p.setClipRect(lp)
        self.discs.paint(p, lambda x, y: self._to_widget(x, y, left))
        if self._zs.zoom > 1.001:
            p.setClipping(False)
            text = f"Zoom {self._zs.zoom * 100:.0f}%  ·  Ctrl+0: video intero"
            box = QRectF(8, 8, p.fontMetrics().horizontalAdvance(text) + 16, 22)
            p.fillRect(box, QColor(0, 0, 0, 150))
            p.setPen(QColor(235, 235, 235))
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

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

    def wheelEvent(self, e) -> None:
        dy = e.angleDelta().y()
        if (self._img is not None and dy and self.discs.enabled
                and e.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self.discs.change(lambda d: d.scaled(1.02 ** (dy / 120)))     # dimensione del disco scelto
            e.accept()
        elif self._img is not None and dy:
            self.zoom_by(1.25 ** (dy / 120), e.position())
            e.accept()

    def mouseMoveEvent(self, e) -> None:
        if self.discs.move(e) or self.editor.move(e):
            return
        if self._drag is None:
            return super().mouseMoveEvent(e)
        d = e.position() - self._drag
        self._drag = e.position()
        self.pan_by(d.x(), d.y())

    def mouseReleaseEvent(self, e) -> None:
        if self.discs.release(e) or self.editor.release(e):
            return
        if self._drag is not None and e.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton):
            self._drag = None
            self.setCursor(self.idle_cursor())

    def mousePressEvent(self, e) -> None:
        if self._img is not None and e.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton):
            if self._zs.zoom > 1.0:                  # trascina il video (tasto centrale o destro)
                self._drag = e.position()
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if self._img is None or e.button() != Qt.MouseButton.LeftButton:
            return
        if self.discs.press(e) or self.editor.press(e):
            return
        if not self.picking:
            r = self._rects()[1]
            frame = turn_at(self._turns, lambda x, y: self._to_widget(x, y, r), e.position())
            if frame is not None:
                self.turn_clicked.emit(frame)
                return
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
