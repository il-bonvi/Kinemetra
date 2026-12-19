"""Catalogo nell'app: la cartella radice e l'obbligo di catalogare ogni video."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QFileDialog, QMessageBox

from kinemetra.catalog import Catalog
from kinemetra.ui.catalog_window import CatalogWindow, import_dialog

KEY = "catalog_root"


def _settings() -> QSettings:
    return QSettings("Kinemetra", "Kinemetra")


def choose_root(win) -> Catalog | None:
    """Chiede la cartella radice del catalogo e la ricorda."""
    cfg = _settings()
    folder = QFileDialog.getExistingDirectory(win, "Scegli (o crea) la cartella del catalogo: "
                                              "qui staranno tutti i video", str(cfg.value(KEY, "")))
    if not folder:
        return None
    cfg.setValue(KEY, folder)
    return Catalog(folder)


def current(win) -> Catalog | None:
    """Il catalogo in uso; alla prima volta (o se la cartella non c'è più) la fa scegliere."""
    root = _settings().value(KEY, "")
    if root and Path(str(root)).is_dir():
        return Catalog(str(root))
    return choose_root(win)


def ensure(win, path: str) -> str | None:
    """Ogni video deve stare nel catalogo. Se `path` è già dentro lo restituisce; altrimenti chiede
    atleta, data, alzata (anche «Senza categoria») e lo mette nel catalogo. None = non si apre."""
    cat = current(win)
    if cat is None:
        QMessageBox.information(win, "Catalogo", "Per aprire un video serve la cartella del catalogo.")
        return None
    if cat.entry_of(path) is not None:
        return path
    entry = import_dialog(cat, win, video=path)
    if entry is None:
        return None
    win.statusBar().showMessage(f"Nel catalogo: {entry.athlete} · {entry.label()}")
    return str(entry.video_path)


def open_catalog(win) -> None:
    cat = current(win)
    if cat is not None:
        CatalogWindow(cat, win.open_path, win).exec()
