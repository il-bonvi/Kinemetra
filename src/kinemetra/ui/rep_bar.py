"""Barra delle ripetizioni sopra la timeline: quale rep e', salto diretto, segna, ripeti, elimina."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLayout, QScrollArea, QWidget

from kinemetra.ui.kit import Button
from kinemetra.ui.kit.chip import Chip


def _button(text: str, variant: str, tip: str, fn) -> Button:
    b = Button(text, variant, tip=tip)
    b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    b.clicked.connect(lambda _c=False: fn())
    return b


class RepBar(QWidget):
    picked = Signal(int)      # posizione della rep (da 0)
    step = Signal(int)        # -1 precedente, +1 successiva
    mark = Signal()
    remove = Signal()
    loop_toggled = Signal()
    toggle_key = Signal()
    set_in = Signal()
    set_out = Signal()
    undo = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lay.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)    # il minimo lo da' minimumSizeHint
        self.title = QLabel()
        self.title.setMinimumWidth(150)
        self.loop = Chip("Ripeti rep  [Maiusc+L]")
        self.loop.setToolTip("Ripete in continuo la rep in cui ti trovi e fa partire il video (Maiusc+L)")
        self.loop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.loop.clicked.connect(lambda _c=False: self.loop_toggled.emit())
        self.prev = _button("◀  [,]", "ghost", "Ripetizione precedente (, o Pag↑)", lambda: self.step.emit(-1))
        self.next = _button("▶  [.]", "ghost", "Ripetizione successiva (. o Pag↓)", lambda: self.step.emit(1))
        holder = QWidget()
        self._row = QHBoxLayout(holder)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(4)
        self._scroll = QScrollArea()                 # tante rep: si scorre, la finestra non si allarga
        self._scroll.setWidget(holder)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setFixedHeight(30)
        self._scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        add = _button("Segna rep  [M]", "secondary",
                      "Da inizio (I) a fine (O); senza fine marcata vale il frame corrente", self.mark.emit)
        self.delete = _button("Elimina rep  [Maiusc+Canc]", "ghost",
                              "Toglie la rep corrente e rimette inizio e fine, per correggerla (Maiusc+Canc)",
                              self.remove.emit)
        lay.addWidget(self.title)
        lay.addWidget(self.prev)
        lay.addWidget(self._scroll, 100)     # largo quanto le rep, cosi' ▶ sta accanto all'ultima
        lay.addWidget(self.next)
        lay.addWidget(self.loop)
        lay.addStretch(1)
        start = _button("Inizio  [I]", "secondary", "Segna l'inizio sul frame corrente", self.set_in.emit)
        end = _button("Fine  [O]", "secondary", "Segna la fine sul frame corrente", self.set_out.emit)
        key = _button("Chiave  [K]", "secondary",
                      "Punto chiave con nome (fondo, lockout...) sul frame corrente, o lo toglie",
                      self.toggle_key.emit)
        self.back = _button("Annulla  [Ctrl+Z]", "ghost",
                            "Annulla l'ultima modifica a rep e punti chiave (Ctrl+Z; Ctrl+Y ripete)", self.undo.emit)
        self.back.setEnabled(False)
        self._history = False
        self._edits = (key, start, end, add)
        self._locked, self._current = False, None
        lay.addWidget(key)
        lay.addWidget(start)
        lay.addWidget(end)
        lay.addWidget(add)
        lay.addWidget(self.delete)
        lay.addWidget(self.back)
        self.chips: list[Chip] = []
        self._buttons = (self.prev, self.next, self.loop, key, start, end, add, self.delete, self.back)
        self._wrapped = False                        # scorciatoie a capo, solo se lo spazio non basta
        self.hide()

    def _wrap(self, on: bool) -> None:
        if on == self._wrapped:
            return
        self._wrapped = on
        old, new = ("  [", "\n[") if on else ("\n[", "  [")
        for b in self._buttons:
            b.setText(b.text().replace(old, new))
        self._scroll.setFixedHeight(46 if on else 30)
        self.layout().activate()

    def minimumSizeHint(self) -> QSize:
        """Il minimo e' quello a due righe: la riga unica non deve allargare la finestra."""
        hint = super().minimumSizeHint()
        if not self._wrapped:
            saved = sum(b.minimumSizeHint().width() for b in self._buttons)
            metrics = [b.fontMetrics() for b in self._buttons]
            short = sum(b.minimumSizeHint().width() - m.horizontalAdvance(b.text())
                        + max(m.horizontalAdvance(part) for part in b.text().split("  "))
                        for b, m in zip(self._buttons, metrics))
            hint.setWidth(hint.width() - saved + short)
        return hint

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        if not self._wrapped:
            self._wide = super().minimumSizeHint().width()
        self._wrap(e.size().width() < self._wide)

    def set_state(self, count: int, current: int | None, seconds: float | None) -> None:
        while len(self.chips) < count:
            i = len(self.chips)
            chip = Chip(str(i + 1))
            chip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            chip.setMinimumWidth(34)
            chip.clicked.connect(lambda _c=False, k=i: self.picked.emit(k))
            self._row.insertWidget(i, chip)
            self.chips.append(chip)
        while len(self.chips) > count:
            chip = self.chips.pop()
            chip.hide()
            chip.deleteLater()
        widths = [max(34, c.sizeHint().width()) for c in self.chips]
        self._scroll.setMaximumWidth(sum(widths) + self._row.spacing() * max(0, len(widths) - 1) + 2)
        for i, chip in enumerate(self.chips):
            chip.setChecked(i == current)
        if current is not None:
            self._scroll.ensureWidgetVisible(self.chips[current], 40, 0)
            self.title.setText(f"<b>Rep {current + 1} di {count}</b> · {seconds:.2f} s".replace(".", ","))
        else:
            self.title.setText(f"{count} rep · fuori rep" if count else "Nessuna rep segnata")
        self._current = current
        self.delete.setEnabled(current is not None and not self._locked)
        self.prev.setEnabled(count > 0)
        self.next.setEnabled(count > 0)

    def set_history(self, can_undo: bool) -> None:
        self._history = can_undo
        self.back.setEnabled(can_undo and not self._locked)

    def set_locked(self, locked: bool) -> None:
        """Con il lucchetto si spengono i pulsanti che modificano; muoversi tra le rep resta possibile."""
        self._locked = locked
        for b in self._edits:
            b.setEnabled(not locked)
        self.back.setEnabled(self._history and not locked)
        self.delete.setEnabled(self._current is not None and not locked)
