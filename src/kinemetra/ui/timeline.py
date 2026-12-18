"""Barra del tempo: posizione, marcatori di inizio/fine e tagli in elenco."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

_IN, _OUT, _KEY = QColor(60, 190, 110), QColor(240, 150, 50), QColor(220, 90, 220)
_CONFIRMED, _PENDING = QColor(80, 200, 120), QColor(255, 170, 40)   # frame rivisti (scheda Correggi)


class Timeline(QWidget):
    seek_requested = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(54)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._n = 0
        self._pos = 0
        self._in: int | None = None
        self._out: int | None = None
        self._segments: list[tuple[int, int]] = []
        self._keys: list[int] = []
        self._confirmed: list[int] = []
        self._pending: list[int] = []

    def set_length(self, n: int) -> None:
        self._n, self._pos = n, 0
        self._in = self._out = None
        self._segments = []
        self._keys = []
        self._confirmed, self._pending = [], []
        self.update()

    def set_reviewed(self, confirmed: list[int], pending: list[int]) -> None:
        """Frame confermati (verde) e corretti ma da confermare (arancione), come tacche in alto."""
        self._confirmed, self._pending = list(confirmed), list(pending)
        self.update()

    def set_keys(self, keys: list[int]) -> None:
        self._keys = list(keys)
        self.update()

    def set_position(self, i: int) -> None:
        self._pos = i
        self.update()

    def set_marks(self, start: int | None, end: int | None) -> None:
        self._in, self._out = start, end
        self.update()

    def set_segments(self, segments: list[tuple[int, int]]) -> None:
        self._segments = segments
        self.update()

    # geometria: un frame occupa una fetta di larghezza uguale della barra
    def _track(self) -> QRectF:
        return QRectF(8, 20, max(1, self.width() - 16), 22)

    def _x(self, frame: float) -> float:
        t = self._track()
        return t.left() + t.width() * frame / max(1, self._n)

    def _frame_at(self, x: float) -> int:
        t = self._track()
        return int((x - t.left()) / t.width() * self._n)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = self._track()
        pal = self.palette()
        p.fillRect(t, pal.alternateBase())
        p.setPen(QPen(pal.mid().color()))
        p.drawRect(t)
        if self._n <= 0:
            return
        band = pal.highlight().color()
        band.setAlpha(110)
        for s, e in self._segments:
            p.fillRect(QRectF(self._x(s), t.top() + 12, self._x(e + 1) - self._x(s), 10), band)
        if self._in is not None and self._out is not None and self._out >= self._in:
            c = QColor(_IN)
            c.setAlpha(70)
            p.fillRect(QRectF(self._x(self._in), t.top(), self._x(self._out + 1) - self._x(self._in),
                              t.height()), c)
        for frames, color in ((self._pending, _PENDING), (self._confirmed, _CONFIRMED)):
            for f in frames:                              # tacca larga almeno 2 pixel, anche con molti frame
                p.fillRect(QRectF(self._x(f), t.top() + 1, max(2.0, self._x(f + 1) - self._x(f)), 7), color)
        p.setPen(QPen(_KEY, 2))
        p.setBrush(_KEY)
        for k in self._keys:  # punti chiave del confronto
            x = self._x(k + 0.5)
            p.drawLine(QPointF(x, t.top()), QPointF(x, t.bottom()))
            p.drawPolygon(QPolygonF([QPointF(x - 4, t.bottom() + 6), QPointF(x, t.bottom() + 1),
                                     QPointF(x + 4, t.bottom() + 6)]))
        self._marker(p, self._in, _IN, left=True)
        self._marker(p, self._out, _OUT, left=False)
        p.setPen(QPen(pal.text().color(), 2))
        x = self._x(self._pos + 0.5)
        p.drawLine(QPointF(x, t.top() - 6), QPointF(x, t.bottom() + 4))

    def _marker(self, p: QPainter, frame: int | None, color: QColor, left: bool) -> None:
        if frame is None:
            return
        t = self._track()
        x = self._x(frame if left else frame + 1)
        d = 7 if left else -7
        p.setPen(QPen(color, 2))
        p.drawLine(QPointF(x, t.top() - 8), QPointF(x, t.bottom()))
        p.setBrush(color)
        p.drawPolygon(QPolygonF([QPointF(x, t.top() - 8), QPointF(x + d, t.top() - 8),
                                 QPointF(x, t.top() - 1)]))

    def _seek_to(self, x: float) -> None:
        if self._n > 0:
            self.seek_requested.emit(max(0, min(self._n - 1, self._frame_at(x))))

    def mousePressEvent(self, e) -> None:
        self._seek_to(e.position().x())

    def mouseMoveEvent(self, e) -> None:
        if e.buttons() & Qt.MouseButton.LeftButton:
            self._seek_to(e.position().x())

    def wheelEvent(self, e) -> None:
        step = 10 if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
        delta = e.angleDelta().y() or e.angleDelta().x()
        if delta and self._n > 0:
            self.seek_requested.emit(max(0, min(self._n - 1, self._pos + (step if delta < 0 else -step))))
