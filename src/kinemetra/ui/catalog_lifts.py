"""Elenco dei tipi di alzata: crea, rinomina, elimina (solo se non usati)."""

from __future__ import annotations

from PySide6.QtWidgets import (QDialog, QHBoxLayout, QInputDialog, QListWidget, QMessageBox, QPushButton,
                               QVBoxLayout)

from kinemetra.catalog import Catalog


class LiftTypesDialog(QDialog):
    def __init__(self, catalog: Catalog, parent=None) -> None:
        super().__init__(parent)
        self.catalog = catalog
        self.setWindowTitle("Tipi di alzata")
        self.resize(320, 380)
        self.names = QListWidget()
        row = QHBoxLayout()
        for text, fn in (("Nuovo…", self.new), ("Rinomina…", self.rename), ("Elimina", self.remove)):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, f=fn: f())
            row.addWidget(b)
        lay = QVBoxLayout(self)
        lay.addWidget(self.names, 1)
        lay.addLayout(row)
        self.refresh()

    def refresh(self) -> None:
        self.names.clear()
        self.names.addItems(self.catalog.lifts())

    def _current(self) -> str | None:
        item = self.names.currentItem()
        return item.text() if item else None

    def _try(self, fn, *args) -> None:
        try:
            fn(*args)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Non riuscito", str(exc))
        self.refresh()

    def new(self) -> None:
        name, ok = QInputDialog.getText(self, "Nuovo tipo di alzata", "Nome:")
        if ok and name.strip():
            self._try(self.catalog.add_lift_type, name)

    def rename(self) -> None:
        old = self._current()
        if old is None:
            return
        name, ok = QInputDialog.getText(self, "Rinomina", f"Nuovo nome per «{old}» (vale anche per le alzate che lo usano):",
                                        text=old)
        if ok and name.strip():
            self._try(self.catalog.rename_lift_type, old, name)

    def remove(self) -> None:
        old = self._current()
        if old is not None:
            self._try(self.catalog.remove_lift_type, old)
