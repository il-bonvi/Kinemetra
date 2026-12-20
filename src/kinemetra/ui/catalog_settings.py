"""Impostazioni → Catalogo: cartella radice, tipi di alzata e unione di «Senza categoria», in un posto solo."""

from __future__ import annotations

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QVBoxLayout

from kinemetra.catalog import UNCATEGORIZED, Catalog
from kinemetra.ui.catalog_lifts import LiftTypesPanel
from kinemetra.ui.kit import Button


def _title(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setObjectName("GroupHead")
    return lb


class CatalogSettings(QDialog):
    def __init__(self, catalog: Catalog, choose_root, parent=None) -> None:
        super().__init__(parent)
        self.catalog = catalog
        self._choose_root = choose_root
        self.setWindowTitle("Impostazioni · Catalogo")
        self.resize(460, 520)
        lay = QVBoxLayout(self)
        lay.setSpacing(8)

        lay.addWidget(_title("Cartella del catalogo"))
        self.root = QLabel()
        self.root.setWordWrap(True)
        self.root.setObjectName("Muted")
        self.change = Button("Cambia cartella…", "secondary")
        self.change.clicked.connect(lambda _c=False: self._change_root())
        lay.addWidget(self.root)
        lay.addWidget(self.change)

        lay.addSpacing(8)
        lay.addWidget(_title("Tipi di alzata"))
        self.types = LiftTypesPanel(catalog)
        lay.addWidget(self.types, 1)

        self.legacy_head = _title("Video «Senza categoria»")
        self.legacy_btn = Button(f"Unisci in {UNCATEGORIZED}", "secondary")
        self.legacy_btn.clicked.connect(lambda _c=False: self._merge())
        lay.addSpacing(8)
        lay.addWidget(self.legacy_head)
        lay.addWidget(self.legacy_btn)

        close = Button("Chiudi", "primary")
        close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(close)
        lay.addLayout(row)
        self._sync()

    def _sync(self) -> None:
        self.root.setText(str(self.catalog.root))
        found = self.catalog.legacy_found()
        self.legacy_head.setVisible(found)
        self.legacy_btn.setVisible(found)

    def _change_root(self) -> None:
        cat = self._choose_root()
        if cat is not None:
            self.catalog = cat
            self.types.catalog = cat
            self.types.refresh()
            self._sync()

    def _merge(self) -> None:
        self.catalog.merge_legacy()
        self._sync()
