"""Scheda di un'alzata nella griglia: miniatura (primo frame), data, alzata, carico, segni discreti."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from kinemetra.catalog import LiftEntry
from kinemetra.ui import theme, thumbs
from kinemetra.ui.library_drag import moved_enough

W, THUMB_H, TEXT_H = 208, 117, 50


class Card(QWidget):
    clicked = Signal(object, object)            # (card, modificatori)
    double_clicked = Signal(object)
    context_requested = Signal(object, QPoint)
    drag_started = Signal(object)

    def __init__(self, entry: LiftEntry, *, misplaced: bool, analyzed: bool, corrected: bool, parent=None) -> None:
        super().__init__(parent)
        self.entry, self.misplaced, self.analyzed, self.corrected = entry, misplaced, analyzed, corrected
        self.selected = False
        self._press: QPoint | None = None
        self._pix: QPixmap | None = None
        self._asked = False
        self.setFixedSize(W, THUMB_H + TEXT_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        thumbs.shared().ready.connect(self._on_thumb)
        tips = [f"{entry.athlete} · {entry.label()}"]
        if misplaced:
            tips.append("Posizione diversa dai dati: clic destro → Riordina")
        self.setToolTip("\n".join(tips))

    @property
    def key(self) -> str:
        return str(self.entry.folder)

    def set_selected(self, on: bool) -> None:
        if on != self.selected:
            self.selected = on
            self.update()

    def sizeHint(self) -> QSize:
        return QSize(W, THUMB_H + TEXT_H)

    def _on_thumb(self, key: str, img: QImage) -> None:
        if key == self.key and not img.isNull():
            self._pix = QPixmap.fromImage(img)
            self.update()

    def paintEvent(self, _ev) -> None:
        if not self._asked:                      # miniatura pigra: solo quando la scheda si vede davvero
            self._asked = True
            thumbs.shared().request(self.key, self.entry.video_path, self.entry.folder / thumbs.NAME)
        t = theme.tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        body = QRect(0, 0, W, THUMB_H + TEXT_H)
        p.fillRect(body, QColor(t.superficie))
        pic = QRect(0, 0, W, THUMB_H)
        p.fillRect(pic, QColor(t.incavo))
        if self._pix is not None:
            scaled = self._pix.scaled(pic.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                      Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap(pic, scaled, QRect((scaled.width() - W) // 2, (scaled.height() - THUMB_H) // 2, W, THUMB_H))
        e = self.entry
        font = QFont(self.font())
        font.setPixelSize(t.fs_m)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.setPen(QColor(t.testo))
        p.drawText(QRect(10, THUMB_H + 6, W - 20, 20), Qt.AlignmentFlag.AlignVCenter, e.day.strftime("%d/%m/%Y") if e.day else e.day_text)
        font.setWeight(QFont.Weight.Normal)
        font.setPixelSize(t.fs_s)
        p.setFont(font)
        p.setPen(QColor(t.testo_2))
        load = f" · {e.load_kg:g} kg" if e.load_kg is not None else ""
        p.drawText(QRect(10, THUMB_H + 26, W - 20, 18), Qt.AlignmentFlag.AlignVCenter,
                   p.fontMetrics().elidedText(f"{e.lift}{load}", Qt.TextElideMode.ElideRight, W - 20))
        x = W - 12                               # segni: pallini a destra della prima riga
        for on, color in ((self.corrected, t.accento), (self.analyzed, t.ok), (self.misplaced, t.attenzione)):
            if on:
                p.setBrush(QColor(color))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRect(QRect(x - 6, THUMB_H + 13, 6, 6))
                x -= 12
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(t.accento if self.selected else t.linea), 2 if self.selected else 1))
        p.drawRect(body.adjusted(0, 0, -1, -1) if not self.selected else body.adjusted(1, 1, -1, -1))

    def mousePressEvent(self, ev) -> None:
        if ev.button() == Qt.MouseButton.LeftButton:
            self._press = ev.position().toPoint()
            self.clicked.emit(self, ev.modifiers())

    def mouseMoveEvent(self, ev) -> None:
        if self._press is not None and ev.buttons() & Qt.MouseButton.LeftButton \
                and moved_enough(ev.position().toPoint(), self._press):
            self._press = None
            self.drag_started.emit(self)

    def mouseReleaseEvent(self, _ev) -> None:
        self._press = None

    def mouseDoubleClickEvent(self, ev) -> None:
        if ev.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit(self)

    def contextMenuEvent(self, ev) -> None:
        self.context_requested.emit(self, ev.globalPos())
