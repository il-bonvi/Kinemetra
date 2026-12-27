"""Barra del tempo: posizione, marcatori di inizio/fine e tagli in elenco."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from kinemetra.ui.disc_editor import AUTO, LEAD

_IN, _OUT, _KEY = QColor(60, 190, 110), QColor(240, 150, 50), QColor(220, 90, 220)
_REP = QColor(80, 160, 255)
_CONFIRMED, _PENDING = QColor(80, 200, 120), QColor(255, 170, 40)   # frame rivisti (scheda Correggi)
_DISC, _DISC_AUTO = LEAD, AUTO   # dischi disegnati: stessi colori del disegno sul video


class Timeline(QWidget):
    seek_requested = Signal(int)
    rep_edge_moved = Signal(int, str, int)   # rep, "start" | "end", frame richiesto
    rep_edge_released = Signal()
    key_moved = Signal(int, int)             # punto chiave, frame richiesto
    key_released = Signal()
    key_rename = Signal(int)                 # doppio clic sul punto chiave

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
        self._key_names: list[str] = []
        self._confirmed: list[int] = []
        self._pending: list[int] = []
        self._discs: list[int] = []
        self._discs_auto: list[int] = []
        self._reps: list[tuple[int, int]] = []
        self._rep: int | None = None
        self._grab: tuple[int, str] | None = None     # bordo di rep preso col mouse
        self._grab_x, self._dragged = 0.0, False
        self._key: int | None = None                  # punto chiave preso col mouse
        self._locked = False                          # lucchetto: si scorre soltanto
        self.setMouseTracking(True)                   # cursore ↔ passando sui bordi

    def set_length(self, n: int) -> None:
        self._n, self._pos = n, 0
        self._in = self._out = None
        self._segments = []
        self._keys, self._key_names = [], []
        self._confirmed, self._pending = [], []
        self._discs, self._discs_auto = [], []
        self._reps, self._rep = [], None
        self.update()

    def set_reviewed(self, confirmed: list[int], pending: list[int]) -> None:
        """Frame confermati (verde) e corretti ma da confermare (arancione), come tacche in alto."""
        self._confirmed, self._pending = list(confirmed), list(pending)
        self.update()

    def set_discs(self, drawn: list[int], auto: list[int]) -> None:
        """Frame coi dischi disegnati (rosa) e seguiti da controllare (giallo): riga sottile sopra la barra."""
        self._discs, self._discs_auto = list(drawn), list(auto)
        self.update()

    def set_reps(self, reps: list[tuple[int, int]], current: int | None) -> None:
        """Ripetizioni numerate sulla barra; quella corrente e' evidenziata."""
        self._reps, self._rep = list(reps), current
        self.update()

    def set_keys(self, keys: list[int], names: list[str] | None = None) -> None:
        self._keys, self._key_names = list(keys), list(names or [])
        self.update()

    def set_locked(self, locked: bool) -> None:
        """Bloccata, la barra sposta solo il video: niente trascinamenti di bordi e chiavi, niente rinomina."""
        self._locked = locked
        self._grab = self._key = None
        self.unsetCursor()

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
        self._paint_reps(p, t)
        for frames, color in ((self._pending, _PENDING), (self._confirmed, _CONFIRMED)):
            for f in frames:                              # tacca larga almeno 2 pixel, anche con molti frame
                p.fillRect(QRectF(self._x(f), t.top() + 1, max(2.0, self._x(f + 1) - self._x(f)), 7), color)
        for frames, color in ((self._discs, _DISC), (self._discs_auto, _DISC_AUTO)):
            for f in frames:
                p.fillRect(QRectF(self._x(f), t.top() - 4, max(2.0, self._x(f + 1) - self._x(f)), 3), color)
        p.setPen(QPen(_KEY, 2))
        p.setBrush(_KEY)
        for k in self._keys:  # punti chiave
            x = self._x(k + 0.5)
            p.drawLine(QPointF(x, t.top()), QPointF(x, t.bottom()))
            p.drawPolygon(QPolygonF([QPointF(x - 4, t.bottom() + 6), QPointF(x, t.bottom() + 1),
                                     QPointF(x + 4, t.bottom() + 6)]))
        self._paint_key_names(p, t)
        self._marker(p, self._in, _IN, left=True)
        self._marker(p, self._out, _OUT, left=False)
        p.setPen(QPen(pal.text().color(), 2))
        x = self._x(self._pos + 0.5)
        p.drawLine(QPointF(x, t.top() - 6), QPointF(x, t.bottom() + 4))

    def _paint_key_names(self, p: QPainter, t: QRectF) -> None:
        """Il nome sopra la barra; se due si toccherebbero, il secondo si salta (resta il segno)."""
        right = 0.0
        p.setPen(_KEY)
        for k, name in zip(self._keys, self._key_names):
            w = p.fontMetrics().horizontalAdvance(name) + 2
            x = max(0.0, min(self._x(k + 0.5) - w / 2, self.width() - w))
            if x >= right:
                p.drawText(QRectF(x, 0, w, t.top() - 4), Qt.AlignmentFlag.AlignCenter, name)
                right = x + w + 6

    def _paint_reps(self, p: QPainter, t: QRectF) -> None:
        for i, (s, e) in enumerate(self._reps):
            box = QRectF(self._x(s) + 0.5, t.top() + 1, max(2.0, self._x(e + 1) - self._x(s) - 1), t.height() - 2)
            fill = QColor(_REP)
            fill.setAlpha(150 if i == self._rep else 55)
            p.fillRect(box, fill)
            p.setPen(QPen(_REP, 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(box)
            if box.width() >= p.fontMetrics().horizontalAdvance(str(i + 1)) + 2:
                p.setPen(self.palette().text().color())
                p.drawText(box, Qt.AlignmentFlag.AlignCenter, str(i + 1))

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

    def _edge_at(self, pos) -> tuple[int, str] | None:
        """Bordo di rep a meno di 5 pixel; se due rep si toccano, a sinistra la fine e a destra l'inizio."""
        t = self._track()
        if self._n <= 0 or not t.top() <= pos.y() <= t.bottom():
            return None
        x = pos.x()
        near = [(self._x(s if edge == "start" else e + 1), i, edge)
                for i, (s, e) in enumerate(self._reps) for edge in ("start", "end")]
        near = [c for c in near if abs(c[0] - x) <= 5]
        if not near:
            return None
        if len(near) > 1:
            mid = sum(c[0] for c in near) / len(near)
            side = "end" if x < mid else "start"
            near = [c for c in near if c[2] == side] or near
        _x, i, edge = min(near, key=lambda c: abs(c[0] - x))
        return i, edge

    def _key_at(self, pos) -> int | None:
        """Punto chiave a meno di 5 pixel (anche sul triangolo sotto la barra)."""
        t = self._track()
        if self._n <= 0 or not t.top() <= pos.y() <= t.bottom() + 8:
            return None
        near = [(abs(self._x(k + 0.5) - pos.x()), i) for i, k in enumerate(self._keys)]
        d, i = min(near, default=(99.0, 0))
        return i if d <= 5 else None

    def mousePressEvent(self, e) -> None:
        if self._locked:                                # su chiave o bordo va comunque al frame esatto
            key, edge = self._key_at(e.position()), self._edge_at(e.position())
            if key is not None:
                self.seek_requested.emit(self._keys[key])
            elif edge is not None:
                self.seek_requested.emit(self._reps[edge[0]][0 if edge[1] == "start" else 1])
            else:
                self._seek_to(e.position().x())
            return
        self._key = self._key_at(e.position()) if e.button() == Qt.MouseButton.LeftButton else None
        if self._key is not None:                       # clic: va al suo frame; poi si trascina
            self._grab, self._grab_x, self._dragged = None, e.position().x(), False
            self.seek_requested.emit(self._keys[self._key])
            return
        self._grab = self._edge_at(e.position()) if e.button() == Qt.MouseButton.LeftButton else None
        if self._grab is None:
            self._seek_to(e.position().x())
            return
        self._grab_x, self._dragged = e.position().x(), False
        i, edge = self._grab                            # un clic sul bordo va al suo frame esatto
        self.seek_requested.emit(self._reps[i][0 if edge == "start" else 1])

    def mouseDoubleClickEvent(self, e) -> None:
        i = None if self._locked else self._key_at(e.position())
        if i is not None:
            self._grab = self._key = None
            self.key_rename.emit(i)

    def mouseMoveEvent(self, e) -> None:
        x = e.position().x()
        if not e.buttons() & Qt.MouseButton.LeftButton:
            if not self._locked and (self._key_at(e.position()) is not None or self._edge_at(e.position())):
                self.setCursor(Qt.CursorShape.SizeHorCursor)
            else:
                self.unsetCursor()
        elif self._key is not None:
            if self._dragged or abs(x - self._grab_x) > 3:
                self._dragged = True
                self.key_moved.emit(self._key, self._frame_at(x))
        elif self._grab is None:
            self._seek_to(x)
        elif self._dragged or abs(x - self._grab_x) > 3:  # un tremolio nel clic non sposta il bordo
            self._dragged = True
            i, edge = self._grab
            self.rep_edge_moved.emit(i, edge, self._frame_at(x) - (1 if edge == "end" else 0))

    def mouseReleaseEvent(self, _e) -> None:
        if self._grab is not None and self._dragged:
            self.rep_edge_released.emit()
        if self._key is not None and self._dragged:
            self.key_released.emit()
        self._grab = self._key = None

    def wheelEvent(self, e) -> None:
        step = 10 if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
        delta = e.angleDelta().y() or e.angleDelta().x()
        if delta and self._n > 0:
            self.seek_requested.emit(max(0, min(self._n - 1, self._pos + (step if delta < 0 else -step))))
