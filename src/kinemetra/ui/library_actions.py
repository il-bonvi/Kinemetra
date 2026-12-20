"""Azioni sulle alzate scelte nella Libreria: menu contestuale, riordina, elimina, mostra nel file manager."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMenu, QMessageBox

from kinemetra.catalog import LiftEntry


class EntryActions:
    def __init__(self, view) -> None:
        self.v = view                      # LibraryView: `catalog`, `refresh()`, segnali

    def menu(self, entries: list[LiftEntry], pos: QPoint) -> None:
        if not entries:
            return
        one = len(entries) == 1
        m = QMenu(self.v)
        if one:
            m.addAction("Apri", lambda: self.v.open_entry(entries[0]))
        m.addAction("Modifica…" if one else f"Sposta o modifica {len(entries)} alzate…",
                    lambda: self.v.edit_requested.emit(entries))
        bad = [e for e in entries if self.v.catalog.is_misplaced(e)]
        if bad:
            sub = m.addMenu("Riordina")
            sub.addAction("Sposta la cartella dove dicono i dati", lambda: self.reorder(bad, "move"))
            sub.addAction("Aggiorna i dati dal percorso", lambda: self.reorder(bad, "adopt"))
        if one:
            m.addAction("Mostra nel file manager", lambda: self.show(entries[0]))
        m.addSeparator()
        m.addAction("Elimina…", lambda: self.delete(entries))
        m.exec(pos)

    def show(self, e: LiftEntry) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(e.folder)))

    def reorder(self, entries: list[LiftEntry], how: str) -> None:
        cat, done, errors = self.v.catalog, 0, []
        for e in entries:
            try:
                (cat.reorder if how == "move" else cat.adopt_path)(e)
                done += 1
            except (OSError, ValueError) as exc:
                errors.append(str(exc))
        self.v.message.emit(f"Riordinate {done} alzate." + (f" Non riuscito: {errors[0]}" if errors else ""))
        self.v.refresh()

    def delete(self, entries: list[LiftEntry]) -> None:
        what = "questa alzata" if len(entries) == 1 else f"queste {len(entries)} alzate"
        if QMessageBox.question(self.v, "Elimina", f"Eliminare {what} con video, analisi e correzioni? "
                                "Non si può annullare.", defaultButton=QMessageBox.StandardButton.No) \
                != QMessageBox.StandardButton.Yes:
            return
        failed = []
        for e in entries:
            try:
                self.v.catalog.remove(e)
            except (OSError, ValueError) as exc:
                failed.append(str(exc))
        self.v.message.emit(f"Eliminate {len(entries) - len(failed)} alzate." + (f" Non riuscito: {failed[0]}" if failed else ""))
        self.v.refresh()
