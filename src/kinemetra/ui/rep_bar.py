"""Barra delle ripetizioni sopra la timeline: quale rep e', salto diretto, segna, ripeti, elimina."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QScrollArea, QWidget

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
    edge_here = Signal(str)   # "start" | "end": sul frame corrente

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.title = QLabel()
        self.title.setMinimumWidth(150)
        self.prev = _button("◀", "ghost", "Ripetizione precedente (, o Pag↑)", lambda: self.step.emit(-1))
        self.next = _button("▶", "ghost", "Ripetizione successiva (. o Pag↓)", lambda: self.step.emit(1))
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
        self._scroll.setFixedHeight(34)
        self._scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.loop = Chip("Ripeti rep")
        self.loop.setToolTip("Ripete in continuo la rep in cui ti trovi (Maiusc+L)")
        self.loop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.loop.clicked.connect(lambda _c=False: self.loop_toggled.emit())
        add = _button("Segna rep [M]", "secondary",
                      "Da inizio (I) a fine (O); senza fine marcata vale il frame corrente", self.mark.emit)
        self.delete = _button("Elimina rep", "ghost",
                              "Toglie la rep corrente e rimette inizio e fine, per correggerla (Maiusc+Canc)",
                              self.remove.emit)
        start = _button("Inizio qui", "ghost",
                        "Porta l'inizio della rep sul frame corrente (Alt+I); puoi anche trascinarne il bordo",
                        lambda: self.edge_here.emit("start"))
        end = _button("Fine qui", "ghost",
                      "Porta la fine della rep sul frame corrente (Alt+O); puoi anche trascinarne il bordo",
                      lambda: self.edge_here.emit("end"))
        self.edges = (start, end)
        lay.addWidget(self.title)
        lay.addWidget(self.prev)
        lay.addWidget(self._scroll, 100)     # largo quanto le rep, cosi' ▶ sta accanto all'ultima
        lay.addWidget(self.next)
        lay.addStretch(1)
        lay.addWidget(self.loop)
        lay.addWidget(start)
        lay.addWidget(end)
        lay.addWidget(add)
        lay.addWidget(self.delete)
        self.chips: list[Chip] = []
        self.hide()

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
        for b in self.edges:
            b.setEnabled(count > 0)
        for i, chip in enumerate(self.chips):
            chip.setChecked(i == current)
        if current is not None:
            self._scroll.ensureWidgetVisible(self.chips[current], 40, 0)
            self.title.setText(f"<b>Rep {current + 1} di {count}</b> · {seconds:.2f} s".replace(".", ","))
        else:
            self.title.setText(f"{count} rep · fuori rep" if count else "Nessuna rep segnata")
        self.delete.setEnabled(current is not None)
        self.prev.setEnabled(count > 0)
        self.next.setEnabled(count > 0)
