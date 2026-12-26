"""Sezione «Disco» della scheda Bilanciere: disegno sul video."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox, QVBoxLayout, QWidget

from kinemetra.ui.kit import Section

HELP = ("• Trascina dal centro: nuovo cerchio\n"
        "• Dentro il cerchio: sposta\n"
        "• Bordo o Ctrl+rotella: dimensione\n"
        "• Quadratino: schiaccia e ruota\n"
        "• Alt+frecce: 1 px (con Maiusc 10)\n"
        "• 5 punti (pulsante, o Maiusc+clic): ellisse; Ctrl+Z toglie l'ultimo\n"
        "• Ctrl+clic: estremità senza disco\n"
        "• Rosa = da seguire, azzurro = altri dischi\n"
        "• Giallo = seguito in automatico: controlla; Invio lo conferma\n"
        "• Tratteggiato = proposta, non ancora salvata (X la nasconde)")


class DiscSection(Section):
    draw_toggled = Signal(bool)
    confirm_requested = Signal(int)          # di quanti frame avanzare
    five_toggled = Signal(bool)
    hide_toggled = Signal(bool)
    follow_requested = Signal()
    delete_requested = Signal()
    undo_requested = Signal()
    redo_requested = Signal()
    neighbor_requested = Signal(int)
    clear_rep_requested = Signal()
    track_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__("Disco", parent=parent)
        self._buttons: list[QPushButton] = []
        self.draw = self._button("Disegna sul video  [T]", None, "Accende o spegne il disegno  [T]")
        self.draw.setCheckable(True)
        self.add(self.draw)
        self.status = QLabel("Apri un video.")
        self.status.setWordWrap(True)
        self.add(self.status)

        self.tools = QWidget()                    # visibili solo mentre si disegna
        lay = QVBoxLayout(self.tools)
        lay.setContentsMargins(0, 0, 0, 0)
        self.five = self._button("Disegna con 5 punti  [5]", None,
                                 "Ogni clic è un punto del bordo: al quinto nasce l'ellisse  [5]")
        self.five.setCheckable(True)
        self.five.toggled.connect(self.five_toggled.emit)
        lay.addWidget(self.five)
        self.hide_guess = self._button("Nascondi proposta  [X]", None,
                                       "Nei frame non ancora disegnati non mostra il cerchio di prima  [X]")
        self.hide_guess.setCheckable(True)
        self.hide_guess.toggled.connect(self.hide_toggled.emit)
        lay.addWidget(self.hide_guess)
        self.step = QSpinBox()
        self.step.setRange(2, 300)
        self.step.setValue(10)
        self.step.setPrefix("Passo lungo: ")
        self.step.setSuffix(" frame")
        row = QHBoxLayout()
        row.addWidget(self._button("Conferma +1\n[Maiusc+Invio]", lambda: self.confirm_requested.emit(1),
                                   "Salva il disco e va al frame dopo  [Maiusc+Invio]"))
        self.long = self._button("Conferma +10\n[Invio]", lambda: self.confirm_requested.emit(self.step.value()),
                                 "Salva il disco e avanza del passo lungo  [Invio]")
        self.step.valueChanged.connect(lambda v: self.long.setText(f"Conferma +{v}\n[Invio]"))
        row.addWidget(self.long)
        lay.addLayout(row)
        lay.addWidget(self.step)
        lay.addWidget(self._button("Segui fino a fine rep  [Q]", self.track_requested.emit,
                                   "Dal disco di questo frame va avanti da solo; si ferma se è incerto"))
        grid = QGridLayout()
        for i, (text, slot, tip) in enumerate((
                ("◀ Disegnato", lambda: self.neighbor_requested.emit(-1), "Frame disegnato precedente"),
                ("Disegnato ▶", lambda: self.neighbor_requested.emit(1), "Frame disegnato successivo"),
                ("Segui questo\n[F]", self.follow_requested.emit, "Il disco scelto è quello del bilanciere  [F]"),
                ("Elimina\n[Canc]", self.delete_requested.emit, "Elimina il disco scelto  [Canc]"),
                ("Annulla\n[Ctrl+Z]", self.undo_requested.emit, "[Ctrl+Z]"),
                ("Ripeti\n[Ctrl+Y]", self.redo_requested.emit, "[Ctrl+Y]"))):
            grid.addWidget(self._button(text, slot, tip), i // 2, i % 2)
        lay.addLayout(grid)
        self.clear_rep = self._button("Cancella i disegni della rep", self.clear_rep_requested.emit,
                                      "Toglie tutti i dischi disegnati nella rep corrente (chiede conferma)")
        lay.addWidget(self.clear_rep)
        help_box = Section("Comandi col mouse", opened=False)
        note = QLabel(HELP)
        note.setWordWrap(True)
        help_box.add(note)
        lay.addWidget(help_box)
        self.add(self.tools)
        self.tools.hide()
        self.draw.toggled.connect(self.tools.setVisible)
        self.draw.toggled.connect(self.draw_toggled.emit)

    def _button(self, text: str, slot, tip: str) -> QPushButton:
        b = QPushButton(text)
        b.setToolTip(tip)
        if slot is not None:
            b.clicked.connect(lambda _=False: slot())
        self._buttons.append(b)
        return b

    def set_enabled(self, on: bool) -> None:
        for b in self._buttons:
            b.setEnabled(on)
