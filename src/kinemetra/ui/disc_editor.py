"""Disegno dei dischi sul video, come in un programma di grafica.

Trascina su un punto vuoto: cerchio dal centro. Dentro: sposta. Sul bordo: ridimensiona.
Maniglia quadrata: schiaccia e ruota. Ctrl+clic: estremità del bilanciere. Maiusc+clic cinque volte:
ellisse per cinque punti del bordo (corregge il disco che contiene il suo centro)."""

from __future__ import annotations

import math
from dataclasses import replace

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen

from kinemetra.barbell.annotations import with_follow
from kinemetra.barbell.shapes import END, Disc, circle, ellipse_from_points

GRAB = 9.0          # pixel dello schermo entro cui si afferra bordo, maniglia o punto
MIN_DRAG = 6.0      # sotto, è un clic e non un cerchio nuovo
RIM_POINTS = 5
LEAD, OTHER = QColor(255, 80, 200), QColor(70, 200, 255)
AUTO = QColor(255, 190, 40)         # seguito in automatico, da controllare


class DiscEditor(QObject):
    edited = Signal(list)     # dischi del frame dopo una modifica
    message = Signal(str)
    pressed = Signal()        # si sta per disegnare: il video va fermato

    def __init__(self, view) -> None:
        super().__init__(view)
        self.view = view
        self.enabled = False
        self.allowed = True                # False fuori dalle rep
        self.five = False                  # ogni clic è un punto del bordo (senza Maiusc)
        self.discs: list[Disc] = []
        self.saved = False                 # False = proposta (tratteggiata)
        self.selected: int | None = None
        self.rim: list[tuple[float, float]] = []
        self._drag = None                  # (cosa, indice, punto premuto, disco di partenza)
        self._work: list[Disc] | None = None

    def set_enabled(self, on: bool) -> None:
        self.enabled = on
        self._drag = self._work = None
        self.rim = []
        self.view.setCursor(Qt.CursorShape.CrossCursor if on else Qt.CursorShape.ArrowCursor)
        self.view.update()

    def set_five(self, on: bool) -> None:
        self.five, self.rim = on, []
        self.view.update()

    def set_discs(self, discs: list[Disc], saved: bool) -> None:
        self.discs, self.saved = list(discs), saved
        self._drag = self._work = None
        if self.selected is None or self.selected >= len(self.discs):
            self.selected = next((i for i, d in enumerate(self.discs) if d.follow), None)
        self.view.update()

    # --- coordinate --------------------------------------------------------------------
    def _k(self) -> float:
        """Pixel dello schermo per pixel del video."""
        return self.view._rects()[0].width() / self.view._w

    def _video(self, pos: QPointF) -> tuple[float, float]:
        r = self.view._rects()[0]
        return ((pos.x() - r.left()) / r.width() * self.view._w,
                (pos.y() - r.top()) / r.height() * self.view._h)

    def find(self, x: float, y: float) -> tuple[str, int] | None:
        """("handle" | "rim" | "move", indice) sotto il punto del video; prima il disco scelto."""
        k = self._k()
        order = sorted(range(len(self.discs)), key=lambda i: (i != self.selected, self.discs[i].a))
        if self.selected is not None and self.selected < len(self.discs):
            d = self.discs[self.selected]
            if d.kind != END and math.dist((x, y), d.handle()) * k <= GRAB:
                return "handle", self.selected
        for i in order:
            d = self.discs[i]
            if d.kind == END:
                if math.dist((x, y), (d.cx, d.cy)) * k <= GRAB:
                    return "move", i
                continue
            rho = d.rho(x, y)
            if rho > 0 and abs(math.dist((x, y), (d.cx, d.cy)) * (1 - 1 / rho)) * k <= GRAB:
                return "rim", i
            if rho < 1:
                return "move", i
        return None

    # --- modifiche ---------------------------------------------------------------------
    def add(self, disc: Disc) -> None:
        """Aggiunge un disco. In un frame solo proposto, sostituisce la proposta di quello seguito."""
        base = self.discs if self.saved else [d for d in self.discs if not d.follow]
        lead = not any(d.follow for d in base)
        new = base + [replace(disc, follow=lead)]
        self.selected = len(new) - 1
        self._commit(new)

    def _commit(self, discs: list[Disc]) -> None:
        discs = [replace(d, auto=False) for d in discs]     # toccato a mano: controllato
        self.discs, self.saved, self._work = discs, True, None
        self.edited.emit(list(discs))
        self.view.update()

    def change(self, fn) -> bool:
        """Applica `fn(disco) -> disco` a quello scelto."""
        if self.selected is None or self.selected >= len(self.discs):
            return False
        new = list(self.discs)
        new[self.selected] = fn(new[self.selected])
        self._commit(new)
        return True

    def nudge(self, dx: float, dy: float) -> bool:
        return self.change(lambda d: d.moved_to(d.cx + dx, d.cy + dy))

    def delete_selected(self) -> None:
        if self.selected is None or self.selected >= len(self.discs):
            return
        new = [d for i, d in enumerate(self.discs) if i != self.selected]
        self.selected = None
        self._commit(new)

    def follow_selected(self) -> None:
        if self.selected is not None and self.selected < len(self.discs):
            self._commit(with_follow(self.discs, self.selected))

    # --- mouse (restituiscono True se l'evento è stato usato) --------------------------
    def press(self, e) -> bool:
        if not (self.enabled and not self.view.picking and e.button() == Qt.MouseButton.LeftButton):
            return False
        x, y = self._video(e.position())
        if not (0 <= x <= self.view._w and 0 <= y <= self.view._h):
            return True
        if not self.allowed:
            self.message.emit("Qui non si disegna: spostati dentro una rep.")
            return True
        self.pressed.emit()
        mods = e.modifiers()
        if mods & Qt.KeyboardModifier.ControlModifier:
            self.add(Disc(x, y, kind=END))
        elif self.five or mods & Qt.KeyboardModifier.ShiftModifier:
            self._add_rim(x, y)
        else:
            found = self.find(x, y)
            if found is None:
                self.selected = None
                self._drag = ("new", -1, e.position(), None)
            else:
                what, i = found
                self.selected = i
                self._drag = (what, i, e.position(), self.discs[i])
            self.view.update()
        return True

    def _add_rim(self, x: float, y: float) -> None:
        self.rim.append((x, y))
        if len(self.rim) < RIM_POINTS:
            self.message.emit(f"Punto {len(self.rim)} di {RIM_POINTS} sul bordo.")
            self.view.update()
            return
        points, self.rim = self.rim, []
        try:
            self.fit(ellipse_from_points(points))
        except ValueError as exc:
            self.message.emit(str(exc))
            self.view.update()

    def fit(self, new: Disc) -> None:
        """Ellisse dai punti: se il suo centro cade in un disco lo sostituisce, altrimenti si aggiunge."""
        order = sorted(range(len(self.discs)), key=lambda i: (i != self.selected, self.discs[i].a))
        hit = next((i for i in order if self.discs[i].rho(new.cx, new.cy) < 1), None)
        if hit is None:
            self.add(new)
            return
        discs = list(self.discs)
        discs[hit] = replace(new, follow=discs[hit].follow)
        self.selected = hit
        self._commit(discs)

    def drop_rim_point(self) -> bool:
        """Toglie l'ultimo punto sul bordo non ancora usato."""
        if not self.rim:
            return False
        self.rim.pop()
        self.view.update()
        return True

    def move(self, e) -> bool:
        if self._drag is None:
            return False
        what, i, start, disc = self._drag
        dist = math.hypot(e.position().x() - start.x(), e.position().y() - start.y())
        if self._work is None and dist < (MIN_DRAG if what == "new" else 1.5):
            return True
        x, y = self._video(e.position())
        sx, sy = self._video(start)
        if what == "new":
            self._work = [circle(sx, sy, math.dist((sx, sy), (x, y)))]
        else:
            new = list(self.discs)
            if what == "move":
                new[i] = disc.moved_to(disc.cx + x - sx, disc.cy + y - sy)
            elif what == "rim":
                new[i] = disc.scaled(max(disc.rho(x, y), 3.0 / max(disc.a, 1e-6)))
            else:
                new[i] = disc.squashed(x, y)
            self._work = new
        self.view.update()
        return True

    def release(self, e) -> bool:
        if self._drag is None or e.button() != Qt.MouseButton.LeftButton:
            return False
        what = self._drag[0]
        self._drag = None
        work, self._work = self._work, None
        if work is not None:
            if what == "new":
                self.add(work[0])
            else:
                self._commit(work)
        self.view.update()
        return True

    # --- disegno -----------------------------------------------------------------------
    def paint(self, p: QPainter, to_widget) -> None:
        if not self.enabled:
            return
        new = self._drag is not None and self._drag[0] == "new"
        discs = self.discs + (self._work or []) if new else (self._work or self.discs)
        k = self._k()
        for i, d in enumerate(discs):
            dashed = not self.saved and i < len(self.discs) and self._work is None
            color = AUTO if d.auto else LEAD if d.follow else OTHER
            self._shape(p, to_widget(d.cx, d.cy), d, k, color, dashed, i == self.selected)
            if i == self.selected and d.kind != END:
                h = to_widget(*d.handle())
                p.setPen(QPen(QColor(0, 0, 0), 1))
                p.setBrush(QColor(255, 255, 255))
                p.drawRect(QRectF(h.x() - 4, h.y() - 4, 8, 8))
        p.setPen(QPen(QColor(255, 255, 255), 2))
        for pt in self.rim:
            p.drawEllipse(to_widget(*pt), 3, 3)

    @staticmethod
    def _shape(p: QPainter, c: QPointF, d: Disc, k: float, color: QColor, dashed: bool, chosen: bool) -> None:
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.save()
        p.translate(c)
        p.rotate(d.angle)
        for pen in (QPen(QColor(0, 0, 0, 150), 3), QPen(color, 2 if chosen else 1.4)):
            if dashed:
                pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            if d.kind == END:
                p.drawEllipse(QPointF(0, 0), 7, 7)
            else:
                p.drawEllipse(QPointF(0, 0), d.a * k, d.b * k)
            p.drawLine(QPointF(-6, 0), QPointF(6, 0))      # mirino sul centro
            p.drawLine(QPointF(0, -6), QPointF(0, 6))
        p.restore()
