"""Picker: campo con ricerca per scegliere un nome esistente o crearne uno nuovo.

Scrivendo si filtra chi esiste; se il testo non corrisponde a nessuno la prima voce è «+ Crea "…"» e
accanto al campo compare «nuovo»: così è chiaro quando si crea e quando si sceglie. Il chip fisso
«Uncategorized» salta la scelta. Il valore non è mai vuoto: vuoto = Uncategorized."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import QCompleter, QHBoxLayout, QLabel, QLineEdit, QWidget

from kinemetra.catalog import UNCATEGORIZED, is_uncategorized
from kinemetra.ui.kit.chip import Chip

_VALUE = Qt.ItemDataRole.UserRole


class Picker(QWidget):
    changed = Signal(str)                  # il valore (mai vuoto)

    def __init__(self, placeholder: str, items: list[str] | None = None, parent=None) -> None:
        super().__init__(parent)
        self._items: list[str] = []
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(placeholder)
        self.tag = QLabel("nuovo")
        self.tag.setObjectName("Tag")
        self.chip = Chip(UNCATEGORIZED)
        self.chip.setToolTip(f"Salta la scelta: «{UNCATEGORIZED}»")
        self.model = QStandardItemModel(self)
        self.completer = QCompleter(self.model, self)
        self.completer.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self.completer.setCompletionRole(_VALUE)
        self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.edit.setCompleter(self.completer)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addWidget(self.edit, 1)
        lay.addWidget(self.tag)
        lay.addWidget(self.chip)
        self.edit.textChanged.connect(lambda _t: (self._refresh(), self._sync()))
        self.chip.clicked.connect(lambda _c=False: self.set_value(UNCATEGORIZED))
        self.set_items(items or [])
        self._sync()

    def set_items(self, items: list[str]) -> None:
        self._items = [i for i in items if not is_uncategorized(i)]
        self._refresh()

    def value(self) -> str:
        text = self.edit.text().strip()
        return UNCATEGORIZED if not text or is_uncategorized(text) else text

    def set_value(self, text: str) -> None:
        self.edit.setText("" if is_uncategorized(text) else text)
        self._sync()

    def is_new(self) -> bool:
        v = self.value()
        return not is_uncategorized(v) and v.casefold() not in {i.casefold() for i in self._items}

    def _refresh(self) -> None:
        """Rifà l'elenco: «+ Crea» in testa se serve, poi chi corrisponde al testo."""
        text = self.edit.text().strip()
        self.model.clear()
        if text and not is_uncategorized(text) and text.casefold() not in {i.casefold() for i in self._items}:
            it = QStandardItem(f"+ Crea «{text}»")
            f = QFont(it.font())
            f.setBold(True)
            it.setFont(f)
            it.setData(text, _VALUE)
            self.model.appendRow(it)
        for name in self._items:
            if text.casefold() in name.casefold():
                it = QStandardItem(name)
                it.setData(name, _VALUE)
                self.model.appendRow(it)

    def _sync(self) -> None:
        self.tag.setVisible(self.is_new())
        self.chip.setChecked(is_uncategorized(self.value()))
        self.changed.emit(self.value())
