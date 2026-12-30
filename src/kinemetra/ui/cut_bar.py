"""Barra di taglio: striscia di miniature con i tagli da trascinare.

Clic e trascinamento scorrono il video, ovunque. Solo le maniglie gialle cambiano un taglio.
Con Maiusc: trascinando in un punto libero nasce un taglio, trascinando un taglio lo si sposta.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from kinemetra.ui.filmstrip import COUNT, Filmstrip
from kinemetra.ui.segments import SegmentList
from kinemetra.ui.timecode import format_time

_CUT = QColor(255, 204, 51)
_GRIP = 14          # larghezza delle maniglie
_SIDE = 16          # margine: le maniglie ai bordi del video restano afferrabili
_TOP, _H = 24, 56   # righello sopra, striscia sotto


class CutBar(QWidget):
    seek_requested = Signal(int)
    edited = Signal()           # tagli cambiati durante un trascinamento
    selected = Signal(int)      # taglio scelto (-1 = nessuno)

    def __init__(self, segments: SegmentList, parent=None) -> None:
        super().__init__(parent)
        self.setFixedHeight(_TOP + _H + 22)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.segments = segments
        self.current = -1
        self._n, self._pos, self._fps = 0, 0, 25.0
        self._thumbs: dict = {}
        self._loader: Filmstrip | None = None
        self._path = None
        self._drag: str | None = None  # "scrub" | "new" | "start" | "end" | "move"
        self._press_x, self._press_frame, self._moved = 0.0, 0, False
        self._origin = (0, 0)
        self._offset = 0.0  # distanza tra mouse e bordo preso: il bordo non salta sotto il cursore

    # --- video -------------------------------------------------------------------------
    def set_video(self, path, fps: float, n_frames: int) -> None:
        self.release()
        self._path, self._fps, self._n = path, fps, n_frames
        self._pos, self.current, self._drag = 0, -1, None
        if self.isVisible():
            self._load()
        self.update()

    def release(self) -> None:
        """Ferma la lettura e lascia libero il file."""
        if self._loader:
            self._loader.ready.disconnect()
            self._loader.stop()
            self._loader = None
        self._thumbs = {}
        self._path = None

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._load()

    def _load(self) -> None:
        if self._path and not self._loader:
            self._loader = Filmstrip(self._path, self._n, self)
            self._loader.ready.connect(self._add_thumb)
            self._loader.start()

    def _add_thumb(self, k: int, image) -> None:
        self._thumbs[k] = image
        self.update()

    def set_position(self, i: int) -> None:
        self._pos = i
        self.update()

    def select(self, i: int) -> None:
        self.current = i if 0 <= i < len(self.segments) else -1
        self.update()

    # --- geometria ---------------------------------------------------------------------
    def _track(self) -> QRectF:
        return QRectF(_SIDE, _TOP, max(1, self.width() - 2 * _SIDE), _H)

    def x_of(self, frame: float) -> float:
        t = self._track()
        return t.left() + t.width() * frame / max(1, self._n)

    def frame_at(self, x: float) -> int:
        """Confine tra frame piu' vicino a `x`, tra 0 e il numero di frame."""
        t = self._track()
        return max(0, min(self._n, round((x - t.left()) / t.width() * self._n)))

    def _box(self, i: int) -> QRectF:
        s = self.segments[i]
        return QRectF(self.x_of(s.start), _TOP, max(2.0, self.x_of(s.end + 1) - self.x_of(s.start)), _H)

    def _hit(self, pos, shift: bool = False) -> tuple[str, int]:
        """Cosa c'e' sotto il mouse: ("start"|"end"|"move", taglio), ("new", -1) o ("scrub", taglio o -1)."""
        if pos.y() < _TOP:
            return "scrub", -1
        order = sorted(range(len(self.segments)), key=lambda i: i != self.current)  # quello scelto vince
        x = pos.x()
        # le maniglie stanno fuori dal taglio, cosi' anche uno cortissimo si afferra e si sposta
        for i in order:
            b = self._box(i)
            if b.left() - _GRIP <= x <= b.left() + 3:
                return "start", i
            if b.right() - 3 <= x <= b.right() + _GRIP:
                return "end", i
        for i in order:
            if self._box(i).left() < x < self._box(i).right():
                return ("move" if shift else "scrub"), i
        return ("new" if shift else "scrub"), -1

    # --- mouse -------------------------------------------------------------------------
    def mousePressEvent(self, e) -> None:
        if self._n <= 0 or e.button() != Qt.MouseButton.LeftButton:
            return
        kind, i = self._hit(e.position(), bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier))
        self._drag, self._press_x, self._moved = kind, e.position().x(), False
        self._press_frame = self.frame_at(e.position().x())
        if i >= 0:
            self.current = i
            s = self.segments[i]
            self._origin = (s.start, s.end)
            self.selected.emit(i)
        self._offset = 0.0
        if kind in ("start", "end"):
            box = self._box(i)
            self._offset = self._press_x - (box.left() if kind == "start" else box.right())
        if kind == "start":
            self.seek_requested.emit(self.segments[i].start)
        elif kind == "end":
            self.seek_requested.emit(self.segments[i].end)
        else:
            self._seek(self._press_frame)
        self.update()

    def mouseMoveEvent(self, e) -> None:
        if self._drag is None or not e.buttons() & Qt.MouseButton.LeftButton:
            shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            kind = self._hit(e.position(), shift)[0] if self._n > 0 else "scrub"
            shapes = {"start": Qt.CursorShape.SizeHorCursor, "end": Qt.CursorShape.SizeHorCursor,
                      "move": Qt.CursorShape.OpenHandCursor, "new": Qt.CursorShape.CrossCursor}
            self.setCursor(shapes.get(kind, Qt.CursorShape.PointingHandCursor))
            return
        x = e.position().x()
        frame = self.frame_at(x - self._offset)
        if self._drag == "scrub":
            self._seek(frame)
            return
        if not self._moved and abs(x - self._press_x) <= 3:
            return  # un tremolio nel clic non crea e non sposta niente
        if self._drag == "new":
            gap = self.segments.gap(min(self._press_frame, self._n - 1), self._n)
            if gap is None:
                return
            start, end = self._span(self._press_frame, frame, gap)
            if not self._moved:
                self.current = self.segments.add(start, end)
                self.selected.emit(self.current)
            else:
                self.current = self.segments.set(self.current, start, end)
            self._seek(start if frame < self._press_frame else end)
        else:
            self._drag_clip(frame)
        self._moved = True
        self.edited.emit()
        self.update()

    def mouseReleaseEvent(self, e) -> None:
        if self._drag == "move" and not self._moved:
            self._seek(self.frame_at(e.position().x()))
        self._drag = None
        self.update()

    @staticmethod
    def _span(a: int, b: int, gap: tuple[int, int]) -> tuple[int, int]:
        lo, hi = gap
        start = max(lo, min(min(a, b), hi))
        end = max(start, min(max(a, b) - 1, hi))
        return start, end

    def _limits(self, start: int, end: int) -> tuple[int, int]:
        """Fin dove puo' arrivare il taglio scelto senza entrare nei vicini."""
        others = [s for i, s in enumerate(self.segments) if i != self.current]
        lo = max((s.end + 1 for s in others if s.end < start), default=0)
        hi = min((s.start - 1 for s in others if s.start > end), default=self._n - 1)
        return lo, hi

    def _drag_clip(self, frame: int) -> None:
        s = self.segments[self.current]
        start, end = s.start, s.end
        lo, hi = self._limits(start, end)
        if self._drag == "start":
            start = max(lo, min(frame, end))
            show = start
        elif self._drag == "end":
            end = max(start, min(frame - 1, hi))
            show = end
        else:
            a, b = self._origin
            lo, hi = self._limits(start, end)
            shift = max(lo - a, min(frame - self._press_frame, hi - b))
            start, end = a + shift, b + shift
            show = start
        self.current = self.segments.set(self.current, start, end)
        self._seek(show)

    def _seek(self, frame: int) -> None:
        if self._n > 0:
            self.seek_requested.emit(max(0, min(self._n - 1, frame)))

    def wheelEvent(self, e) -> None:
        step = 10 if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
        delta = e.angleDelta().y() or e.angleDelta().x()
        if delta:
            self._seek(self._pos + (step if delta < 0 else -step))

    # --- disegno -----------------------------------------------------------------------
    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = self._track()
        pal = self.palette()
        text = pal.text().color()
        p.fillRect(t, pal.alternateBase())
        if self._n <= 0:
            return
        slot = t.width() / COUNT
        for k, img in self._thumbs.items():
            cell = QRectF(t.left() + k * slot, t.top(), slot + 0.5, t.height())
            w = min(img.width(), cell.width() * img.height() / cell.height())
            p.drawImage(cell, img, QRectF((img.width() - w) / 2, 0, w, img.height()))
        self._paint_outside(p, t)
        for i in range(len(self.segments)):
            if i != self.current:
                self._paint_clip(p, i)
        if 0 <= self.current < len(self.segments):
            self._paint_clip(p, self.current)
        x = self.x_of(self._pos + 0.5)
        p.setPen(QPen(text, 2))
        p.drawLine(QPointF(x, t.top() - 8), QPointF(x, t.bottom() + 3))
        label = format_time(self._pos, self._fps)
        w = p.fontMetrics().horizontalAdvance(label) + 8
        p.drawText(QRectF(max(0.0, min(x - w / 2, self.width() - w)), 0, w, _TOP - 8),
                   Qt.AlignmentFlag.AlignCenter, label)
        p.setPen(pal.placeholderText().color())
        p.drawText(QRectF(t.left(), t.bottom() + 4, t.width(), 18), Qt.AlignmentFlag.AlignCenter, self.caption())

    def caption(self) -> str:
        if not len(self.segments):
            return "Taglio: tasto X, oppure I e O, oppure Maiusc+trascina"
        if 0 <= self.current < len(self.segments):
            s = self.segments[self.current]
            return (f"Taglio {self.current + 1}: {format_time(s.start, self._fps)} → "
                    f"{format_time(s.end + 1, self._fps)}  ({s.n_frames / self._fps:.2f} s)")
        return "Altro taglio: tasto X, oppure Maiusc+trascina"

    def _paint_outside(self, p: QPainter, t: QRectF) -> None:
        """Scurisce cio' che non sta in nessun taglio: e' quello che si scarta."""
        if not len(self.segments):
            return
        shade = QColor(0, 0, 0, 170)
        x = t.left()
        for i in range(len(self.segments)):
            b = self._box(i)
            if b.left() > x:
                p.fillRect(QRectF(x, t.top(), b.left() - x, t.height()), shade)
            x = max(x, b.right())
        if t.right() > x:
            p.fillRect(QRectF(x, t.top(), t.right() - x, t.height()), shade)

    def _paint_clip(self, p: QPainter, i: int) -> None:
        b = self._box(i)
        color = QColor(_CUT)
        if i != self.current:
            color.setAlpha(150)
        p.setPen(QPen(color, 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(b)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        for x in (b.left() - _GRIP, b.right()):
            p.drawRoundedRect(QRectF(x, b.top() - 1.5, _GRIP, b.height() + 3), 4, 4)
        p.setPen(QPen(QColor(40, 30, 0), 2))
        for x in (b.left() - _GRIP / 2, b.right() + _GRIP / 2):
            p.drawLine(QPointF(x, b.center().y() - 9), QPointF(x, b.center().y() + 9))
        number = str(i + 1)
        if b.width() >= 22:
            badge = QRectF(b.left() + 4, b.top() + 4, 18, 18)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color)
            p.drawRoundedRect(badge, 3, 3)
            p.setPen(QColor(40, 30, 0))
            p.drawText(badge, Qt.AlignmentFlag.AlignCenter, number)
