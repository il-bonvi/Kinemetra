"""Catalogo nell'app: la cartella radice e l'obbligo di catalogare ogni video, senza dialoghi modali.

Un video fuori catalogo non blocca niente: compare la barra di importazione (con «Uncategorized» a un clic)
e, finito, il video si apre da solo. Le stanze sono due: Libreria e Editor."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QFileDialog

from kinemetra.catalog import Catalog, LiftEntry

KEY = "catalog_root"
VIDEO_FILTER = "Video (*.mp4 *.mov *.m4v *.avi *.mkv *.mts *.mxf);;Tutti i file (*)"


def _settings() -> QSettings:
    return QSettings("Kinemetra", "Kinemetra")


def saved(win=None) -> Catalog | None:
    """Il catalogo già scelto, senza chiedere niente (None se manca o la cartella non c'è più)."""
    root = _settings().value(KEY, "")
    return Catalog(str(root)) if root and Path(str(root)).is_dir() else None


def choose_root(win) -> Catalog | None:
    """Chiede la cartella radice del catalogo e la ricorda."""
    cfg = _settings()
    folder = QFileDialog.getExistingDirectory(win, "Scegli (o crea) la cartella del catalogo: "
                                              "qui staranno tutti i video", str(cfg.value(KEY, "")))
    if not folder:
        return None
    cfg.setValue(KEY, folder)
    cat = Catalog(folder)
    win.library.set_catalog(cat)
    return cat


def current(win) -> Catalog | None:
    """Il catalogo in uso; alla prima volta (o se la cartella non c'è più) la fa scegliere."""
    return saved() or choose_root(win)


def request(win, path: str, then: Callable[[str], None]) -> None:
    """Porta `path` nel catalogo e poi chiama `then(percorso)`: subito se è già dentro, altrimenti dopo
    l'importazione dalla barra. Se la cartella del catalogo non si sceglie, il video non si apre."""
    cat = current(win)
    if cat is None:
        win.statusBar().showMessage("Per aprire un video serve la cartella del catalogo.")
        return
    if cat.entry_of(path) is not None:
        then(path)
        return
    _show_bar(win, cat, [path], then)


def start_import(win, paths: list[str], then: Callable[[str], None] | None = None) -> None:
    """Barra di importazione per `paths`; senza percorsi chiede quali video scegliere."""
    cat = current(win)
    if cat is None:
        return
    if not paths:
        paths, _ = QFileDialog.getOpenFileNames(win, "Importa video", str(_settings().value("last_dir", "")), VIDEO_FILTER)
        if not paths:
            return
        _settings().setValue("last_dir", str(Path(paths[0]).parent))
    _show_bar(win, cat, paths, then)


def edit(win, entries: list[LiftEntry]) -> None:
    cat = current(win)
    if cat is not None and entries:
        win.import_bar.begin_edit(cat, entries)


def _show_bar(win, cat: Catalog, paths: list[str], then) -> None:
    in_library = getattr(win, "stack", None) is not None and win.stack.currentWidget() is win.library
    win.import_bar.begin(cat, paths, then, athlete=win.library.selected_athlete() if in_library else None)
    win.raise_()                               # può arrivare dalla finestra del confronto
    win.statusBar().showMessage("Scegli atleta e alzata, o lascia «Uncategorized», poi «Importa».")


def settings(win) -> None:
    """Impostazioni → Catalogo: cartella, tipi di alzata, unione di «Senza categoria»."""
    from kinemetra.ui.catalog_settings import CatalogSettings

    cat = current(win)
    if cat is not None:
        CatalogSettings(cat, lambda: choose_root(win), win).exec()
        win.library.refresh()


def install(win) -> None:
    """Collega Libreria, barra di importazione e finestra: da chiamare una volta all'avvio."""
    lib, bar = win.library, win.import_bar
    win.gate = lambda path, then: request(win, path, then)
    win.context_of = lambda path: _context(path)
    lib.open_requested.connect(win.open_path)
    lib.import_requested.connect(lambda paths: start_import(win, paths))
    lib.edit_requested.connect(lambda entries: edit(win, entries))
    lib.root_requested.connect(lambda: choose_root(win))
    lib.settings_requested.connect(lambda: settings(win))
    lib.message.connect(win.statusBar().showMessage)
    bar.imported.connect(lambda _e: lib.refresh())
    bar.edited.connect(lambda _e: lib.refresh())
    lib.set_catalog(saved())


def _context(path: str) -> str:
    """«Atleta · data · alzata carico» del video, se sta nel catalogo; altrimenti il nome del file."""
    cat = saved()
    e = cat.entry_of(path) if cat else None
    return f"{e.athlete} · {e.label()}" if e else Path(path).name
