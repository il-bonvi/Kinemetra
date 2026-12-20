"""Griglia delle alzate: per atleta, poi per mese (più recente prima); selezione singola e multipla."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QScrollArea, QVBoxLayout, QWidget

from kinemetra.catalog import UNCATEGORIZED, LiftEntry, is_uncategorized
from kinemetra.ui.kit import FlowLayout
from kinemetra.ui.library_drag import start_drag
from kinemetra.ui.library_card import Card
from kinemetra.ui.library_filters import month_key, status_of

_MONTHS = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre",
           "ottobre", "novembre", "dicembre"]


def month_title(key: str) -> str:
    if not key:
        return "Senza data"
    y, m = key.split("-")
    return f"{_MONTHS[int(m) - 1].capitalize()} {y}"


class LibraryGrid(QScrollArea):
    opened = Signal(object)                    # LiftEntry
    menu_requested = Signal(list, QPoint)      # voci selezionate, posizione
    selection_changed = Signal(list)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.cards: list[Card] = []
        self._sig: list = []
        self._anchor: Card | None = None
        self._host = QWidget()
        self._lay = QVBoxLayout(self._host)
        self._lay.setContentsMargins(20, 14, 20, 20)
        self._lay.setSpacing(6)
        self.setWidget(self._host)

    # --- contenuto ---------------------------------------------------------------------
    def set_entries(self, entries: list[LiftEntry], misplaced: set[str]) -> None:
        sig = [(repr(e), str(e.folder) in misplaced, status_of(e)) for e in entries]
        if sig == self._sig and self.cards:
            return                                  # niente di nuovo: le schede restano (e un trascinamento in corso non si perde)
        self._sig = sig
        keep = {c.key for c in self.cards if c.selected}
        self._host = QWidget()                      # contenitore nuovo: il vecchio, con le sue schede, se ne va intero
        self._lay = QVBoxLayout(self._host)
        self._lay.setContentsMargins(20, 14, 20, 20)
        self._lay.setSpacing(6)
        self.setWidget(self._host)
        self.cards, self._anchor = [], None
        athlete, month, flow = None, None, None
        for e in entries:
            name = UNCATEGORIZED if is_uncategorized(e.athlete) else e.athlete
            if name != athlete:
                athlete, month = name, None
                head = QLabel(name)
                head.setObjectName("GroupHead")
                self._lay.addSpacing(10 if self.cards else 0)
                self._lay.addWidget(head)
            if month_key(e) != month:
                month = month_key(e)
                sub = QLabel(month_title(month))
                sub.setObjectName("Muted")
                self._lay.addWidget(sub)
                flow = FlowLayout(gap=12)
                self._lay.addLayout(flow)
            analyzed, corrected = status_of(e)
            card = Card(e, misplaced=str(e.folder) in misplaced, analyzed=analyzed, corrected=corrected)
            card.clicked.connect(self._click)
            card.drag_started.connect(self._drag)
            card.double_clicked.connect(lambda c: self.opened.emit(c.entry))
            card.context_requested.connect(self._context)
            card.set_selected(card.key in keep)
            flow.addWidget(card)
            self.cards.append(card)
        self._lay.addStretch(1)
        self.selection_changed.emit(self.selected())

    def selected(self) -> list[LiftEntry]:
        return [c.entry for c in self.cards if c.selected]

    def clear_selection(self) -> None:
        for c in self.cards:
            c.set_selected(False)
        self.selection_changed.emit([])

    # --- selezione ---------------------------------------------------------------------
    def _click(self, card: Card, mods) -> None:
        self.setFocus()
        if mods & Qt.KeyboardModifier.ShiftModifier and self._anchor in self.cards:
            a, b = sorted((self.cards.index(self._anchor), self.cards.index(card)))
            for i, c in enumerate(self.cards):
                c.set_selected(a <= i <= b)
        elif mods & Qt.KeyboardModifier.ControlModifier:
            card.set_selected(not card.selected)
            self._anchor = card
        else:
            for c in self.cards:
                c.set_selected(c is card)
            self._anchor = card
        self.selection_changed.emit(self.selected())

    def _drag(self, card: Card) -> None:
        if not card.selected:
            self._click(card, Qt.KeyboardModifier.NoModifier)
        folders = [e.folder for e in self.selected()]
        pic = card.grab().scaledToWidth(110, Qt.TransformationMode.SmoothTransformation)
        start_drag(self, folders, pic)

    def _context(self, card: Card, pos: QPoint) -> None:
        if not card.selected:
            self._click(card, Qt.KeyboardModifier.NoModifier)
        self.menu_requested.emit(self.selected(), pos)

    def keyPressEvent(self, ev) -> None:
        sel = self.selected()
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and len(sel) == 1:
            self.opened.emit(sel[0])
        elif ev.key() == Qt.Key.Key_Escape:
            self.clear_selection()
        elif ev.key() == Qt.Key.Key_A and ev.modifiers() & Qt.KeyboardModifier.ControlModifier:
            for c in self.cards:
                c.set_selected(True)
            self.selection_changed.emit(self.selected())
        else:
            super().keyPressEvent(ev)
