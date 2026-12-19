"""Gestione del catalogo: atleti, tipi di alzata, alzate (atleta → data → alzata); doppio clic apre il video."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QInputDialog, QLabel, QMessageBox, QPushButton,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from kinemetra.catalog import NO_DATE, Catalog, LiftEntry
from kinemetra.ui.catalog_dialog import LiftDialog
from kinemetra.ui.catalog_lifts import LiftTypesDialog

_ALL = "Tutti"


class CatalogWindow(QDialog):
    def __init__(self, catalog: Catalog, open_video: Callable[[str], None], parent=None) -> None:
        super().__init__(parent)
        self.catalog, self._open = catalog, open_video
        self.setWindowTitle(f"Catalogo — {catalog.root}")
        self.resize(620, 640)
        self.athlete, self.lift = QComboBox(), QComboBox()
        top = QHBoxLayout()
        for label, box in (("Atleta", self.athlete), ("Alzata", self.lift)):
            top.addWidget(QLabel(label))
            top.addWidget(box, 1)
            box.currentIndexChanged.connect(self._fill)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemDoubleClicked.connect(lambda *_: self.open_selected())
        self.tree.itemSelectionChanged.connect(self._sync)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.new_athlete_btn = self._btn("Nuovo atleta…", self.new_athlete)
        self.types_btn = self._btn("Tipi di alzata…", self.lift_types)
        self.add_btn = self._btn("Importa video…", self.import_video)
        self.rename_btn = self._btn("Rinomina atleta…", self.rename_athlete)
        self.remove_btn = self._btn("Elimina atleta", self.remove_athlete)
        self.edit_btn = self._btn("Modifica alzata…", self.edit_selected)
        self.open_btn = self._btn("Apri", self.open_selected)
        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(self.tree, 1)
        lay.addWidget(self.info)
        for buttons in ((self.new_athlete_btn, self.types_btn, self.add_btn),
                        (self.rename_btn, self.remove_btn, self.edit_btn, self.open_btn)):
            row = QHBoxLayout()
            for b in buttons:
                row.addWidget(b)
            lay.addLayout(row)
        self.refresh()

    @staticmethod
    def _btn(text: str, fn) -> QPushButton:
        b = QPushButton(text)
        b.clicked.connect(lambda _=False: fn())
        return b

    # --- contenuto ---------------------------------------------------------------------
    def refresh(self) -> None:
        for box, items in ((self.athlete, self.catalog.athletes()), (self.lift, self.catalog.lifts())):
            keep = box.currentText()
            box.blockSignals(True)
            box.clear()
            box.addItems([_ALL, *items])
            box.setCurrentText(keep if keep in items else _ALL)
            box.blockSignals(False)
        self._fill()

    def _fill(self) -> None:
        a, li = self.athlete.currentText(), self.lift.currentText()
        only_a, only_l = (None if a == _ALL else a), (None if li == _ALL else li)
        entries = self.catalog.entries(athlete=only_a, lift=only_l)
        self.tree.clear()
        tops: dict[str, QTreeWidgetItem] = {}
        if only_l is None:                                   # con un filtro di alzata, niente atleti vuoti
            for name in self.catalog.athletes():
                if only_a is None or name == only_a:
                    tops[name] = self._athlete_item(name)
        days: dict[tuple, QTreeWidgetItem] = {}
        for e in entries:
            top = tops.get(e.athlete) or tops.setdefault(e.athlete, self._athlete_item(e.athlete))
            day = days.get((e.athlete, e.day))
            if day is None:
                day = days[(e.athlete, e.day)] = QTreeWidgetItem(top, [e.day.strftime("%d/%m/%Y") if e.day else NO_DATE])
                day.setExpanded(True)
            load = f" · {e.load_kg:g} kg" if e.load_kg is not None else ""
            leaf = QTreeWidgetItem(day, [f"{e.lift}{load}"])
            leaf.setData(0, Qt.UserRole, e)
        for name, item in tops.items():
            if not item.childCount():
                item.setText(0, f"{name}  (nessuna alzata)")
        bad = self.catalog.problems
        self.info.setText(f"{len(entries)} alzate." + (f" {len(bad)} cartelle illeggibili: {bad[0]}" if bad else ""))
        self._sync()

    def _athlete_item(self, name: str) -> QTreeWidgetItem:
        item = QTreeWidgetItem(self.tree, [name])
        item.setData(0, Qt.UserRole + 1, name)
        item.setExpanded(True)
        return item

    def _selected(self) -> LiftEntry | None:
        items = self.tree.selectedItems()
        return items[0].data(0, Qt.UserRole) if items else None

    def _selected_athlete(self) -> str | None:
        """L'atleta della riga scelta (anche se è un'alzata o una data di quell'atleta)."""
        items = self.tree.selectedItems()
        while items:
            item = items[0]
            while item.parent() is not None:
                item = item.parent()
            return item.data(0, Qt.UserRole + 1)
        return None

    def _sync(self) -> None:
        has_entry = self._selected() is not None
        athlete = self._selected_athlete()
        self.open_btn.setEnabled(has_entry)
        self.edit_btn.setEnabled(has_entry)
        self.rename_btn.setEnabled(athlete is not None)
        self.remove_btn.setEnabled(athlete is not None)

    def _try(self, fn, *args) -> bool:
        try:
            fn(*args)
            return True
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Non riuscito", str(exc))
            return False
        finally:
            self.refresh()

    # --- azioni ------------------------------------------------------------------------
    def new_athlete(self) -> None:
        name, ok = QInputDialog.getText(self, "Nuovo atleta", "Nome dell'atleta:")
        if ok and name.strip():
            self._try(self.catalog.add_athlete, name)

    def lift_types(self) -> None:
        LiftTypesDialog(self.catalog, self).exec()
        self.refresh()

    def rename_athlete(self) -> None:
        old = self._selected_athlete()
        if old is None:
            return
        name, ok = QInputDialog.getText(self, "Rinomina atleta", f"Nuovo nome per «{old}» "
                                        "(se esiste già, le alzate vengono unite):", text=old)
        if ok and name.strip():
            self._try(self.catalog.rename_athlete, old, name)

    def remove_athlete(self) -> None:
        name = self._selected_athlete()
        if name is not None:
            self._try(self.catalog.remove_athlete, name)       # rifiuta se ha alzate: niente perdite

    def open_selected(self) -> None:
        e = self._selected()
        if e is None:
            return
        if not e.video_path.is_file():
            QMessageBox.warning(self, "Video mancante", f"Non trovo il video:\n{e.video_path}")
            return
        self._open(str(e.video_path))
        self.accept()

    def edit_selected(self) -> None:
        e = self._selected()
        if e is None:
            return
        dlg = LiftDialog(self.catalog, entry=e, parent=self)
        if dlg.exec():
            self._try(lambda: self.catalog.update(e, **dlg.values()))

    def import_video(self) -> None:
        import_dialog(self.catalog, self)
        self.refresh()


def import_dialog(catalog: Catalog, parent=None, video: str = "") -> LiftEntry | None:
    """Chiede i dati e importa il video; restituisce la nuova voce (None se annullato o non riuscito)."""
    dlg = LiftDialog(catalog, video=video, parent=parent)
    if not dlg.exec():
        return None
    try:
        return catalog.add(dlg.source(), move=dlg.move(), **dlg.values())
    except (OSError, ValueError) as exc:
        QMessageBox.warning(parent, "Importazione non riuscita", str(exc))
        return None
