"""Libreria: colonna atleti, griglia di schede, filtri a chip, importazione per trascinamento."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLineEdit,
                               QListWidgetItem, QMenu, QStackedLayout, QVBoxLayout, QWidget)

from kinemetra.catalog import UNCATEGORIZED, Catalog, LiftEntry, is_uncategorized
from kinemetra.ui.kit import Button, Chip, FlowLayout
from kinemetra.ui.library_actions import EntryActions
from kinemetra.ui.library_drag import AthleteDropList
from kinemetra.ui.library_filters import PERIODS, athlete_counts, filter_entries
from kinemetra.ui.library_grid import LibraryGrid
from kinemetra.ui.library_parts import banner, empty_state, fill_problems, video_files
from kinemetra.ui.library_watch import RootWatcher

_NAME = Qt.ItemDataRole.UserRole


class LibraryView(QWidget):
    open_requested = Signal(str)          # percorso del video da aprire nell'editor
    import_requested = Signal(list)       # percorsi trascinati sulla Libreria
    edit_requested = Signal(list)         # voci da modificare/spostare (barra in modalità modifica)
    settings_requested = Signal()         # Impostazioni del catalogo
    root_requested = Signal()             # serve scegliere la cartella del catalogo
    compare_requested = Signal()          # stanza Confronto
    message = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.catalog: Catalog | None = None
        self._entries: list[LiftEntry] = []
        self._athlete: str | None = None          # None = Tutti
        self._lift: str | None = None
        self._period: str | None = None
        self._filling = False
        self._chip_widgets: list[Chip] = []
        self.actions = EntryActions(self)
        self.watcher = RootWatcher(self)
        self.watcher.changed.connect(self.refresh)
        # colonna atleti
        self.athletes = AthleteDropList()
        self.athletes.lifts_dropped.connect(self._move_to_athlete)
        self.athletes.setObjectName("AthleteList")
        self.athletes.currentItemChanged.connect(self._athlete_changed)
        self.athletes.itemChanged.connect(self._renamed)
        self.athletes.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.athletes.customContextMenuRequested.connect(self._athlete_menu)
        self.new_name = QLineEdit()
        self.new_name.setPlaceholderText("Nome dell'atleta")
        self.new_name.hide()
        self.new_name.returnPressed.connect(self._create_athlete)
        self.add_btn = Button("+ Atleta", "ghost")
        self.add_btn.clicked.connect(lambda _c=False: self._toggle_new())
        self.settings_btn = Button("Impostazioni catalogo", "ghost", tip="Cartella, tipi di alzata, unione «Senza categoria» (Ctrl+,)")
        self.settings_btn.clicked.connect(lambda _c=False: self.settings_requested.emit())
        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.addWidget(self.athletes, 1)
        left.addWidget(self.new_name)
        left.addWidget(self.add_btn)
        left.addWidget(self.settings_btn)
        left_w = QWidget()
        left_w.setLayout(left)
        left_w.setFixedWidth(210)
        # barra superiore e chip
        self.search = QLineEdit()
        self.search.setPlaceholderText("Cerca…   ( / )")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _t: self._apply())
        QShortcut(QKeySequence("/"), self, activated=self.search.setFocus, context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.rescan_btn = Button("Ricontrolla", "ghost", tip="Rilegge le cartelle del catalogo")
        self.rescan_btn.clicked.connect(lambda _c=False: self.refresh())
        self.import_btn = Button("+ Importa", "primary")
        self.import_btn.clicked.connect(lambda _c=False: self.import_requested.emit([]))
        top = QHBoxLayout()
        top.addWidget(self.search, 1)
        top.addWidget(self.rescan_btn)
        top.addWidget(self.import_btn)
        self.chips = FlowLayout(gap=6)
        # avvisi, griglia, stati vuoti
        self.legacy = banner("Ci sono ancora video con la dicitura «Senza categoria».", "Unisci in Uncategorized",
                                   self._merge_legacy)
        self.problems = QFrame()
        self.problems.setObjectName("Banner")
        QVBoxLayout(self.problems).setContentsMargins(12, 8, 12, 8)
        self.problems.hide()
        self.grid = LibraryGrid()
        self.grid.opened.connect(self.open_entry)
        self.grid.menu_requested.connect(self.actions.menu)
        self.stack = QStackedLayout()
        self.stack.addWidget(self.grid)
        self.empty = empty_state("Trascina qui i tuoi video", "Li metti nel catalogo in un gesto.", "Importa",
                                       lambda: self.import_requested.emit([]))
        self.no_root = empty_state("Scegli la cartella del catalogo", "Qui staranno tutti i video.",
                                         "Scegli la cartella", self.root_requested.emit)
        self.no_match = empty_state("Nessun video con questi filtri", "", "", None)
        for w in (self.empty, self.no_root, self.no_match):
            self.stack.addWidget(w)
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        self.compare_btn = Button("⇆   Confronto  —  due alzate o due rep, affiancate o sovrapposte", "secondary",
                                  tip="Apre la stanza Confronto (Ctrl+K)")
        self.compare_btn.setObjectName("CompareHero")
        self.compare_btn.clicked.connect(lambda _c=False: self.compare_requested.emit())
        right.addWidget(self.compare_btn)
        right.addLayout(top)
        right.addLayout(self.chips)
        right.addWidget(self.legacy)
        right.addLayout(self.stack, 1)
        right.addWidget(self.problems)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(14)
        lay.addWidget(left_w)
        lay.addLayout(right, 1)
        app = QApplication.instance()
        if app is not None:                       # tornando all'app dopo aver toccato le cartelle a mano
            app.applicationStateChanged.connect(
                lambda s: self.refresh() if s == Qt.ApplicationState.ApplicationActive and self.isVisible() else None)

    # --- costruzione -------------------------------------------------------------------
    # --- dati --------------------------------------------------------------------------
    def set_catalog(self, catalog: Catalog | None) -> None:
        self.catalog = catalog
        self.watcher.watch(catalog.root if catalog else None)
        self.refresh()

    def refresh(self) -> None:
        cat = self.catalog
        if cat is None or not cat.root.is_dir():
            self._entries = []
            self.stack.setCurrentWidget(self.no_root)
            return
        self._entries = cat.entries()
        self._fill_athletes(cat)
        self._fill_chips(cat)
        self.legacy.setVisible(cat.legacy_found())
        self._fill_problems(cat)
        self._apply()

    def _fill_athletes(self, cat: Catalog) -> None:
        counts = athlete_counts(self._entries)
        names = [UNCATEGORIZED] + [a for a in cat.athletes() if not is_uncategorized(a)]
        self._filling = True
        self.athletes.clear()
        rows = [("Tutti", None, len(self._entries)), *[(n, n, counts.get(n, 0)) for n in names]]
        for label, name, n in rows:
            it = QListWidgetItem(f"{label}   {n}")
            it.setData(_NAME, name if name is not None else "")
            it.setData(Qt.ItemDataRole.UserRole + 1, label)
            self.athletes.addItem(it)
            if name == self._athlete:
                self.athletes.setCurrentItem(it)
        if self.athletes.currentItem() is None:
            self._athlete = None
            self.athletes.setCurrentRow(0)
        self._filling = False

    def _fill_chips(self, cat: Catalog) -> None:
        for c in self._chip_widgets:
            self.chips.removeWidget(c)
            c.setParent(None)
            c.deleteLater()
        self._chip_widgets = []
        lifts = sorted({e.lift for e in self._entries}, key=str.casefold)
        if self._lift not in lifts:
            self._lift = None
        for lift in lifts:
            self.chips.addWidget(self._chip(lift, self._lift == lift, lambda on, v=lift: self._set_filter("lift", v if on else None)))
        for key, label in PERIODS.items():
            self.chips.addWidget(self._chip(label, self._period == key, lambda on, v=key: self._set_filter("period", v if on else None)))

    def _chip(self, text: str, on: bool, fn) -> Chip:
        c = Chip(text, checked=on)
        c.toggled.connect(fn)
        self._chip_widgets.append(c)
        return c

    def _set_filter(self, what: str, value) -> None:
        setattr(self, f"_{what}", value)
        self._fill_chips(self.catalog)           # un solo chip acceso per gruppo
        self._apply()

    def _fill_problems(self, cat: Catalog) -> None:
        fill_problems(self.problems, cat.bad_folders)

    def _apply(self) -> None:
        if self.catalog is None:
            return
        shown = filter_entries(self._entries, athlete=self._athlete, lift=self._lift, period=self._period,
                               text=self.search.text())
        shown.sort(key=lambda e: not is_uncategorized(e.athlete))      # «Uncategorized» sempre in cima (ordine stabile)
        bad = {str(e.folder) for e in shown if self.catalog.is_misplaced(e)}
        self.grid.set_entries(shown, bad)
        self.stack.setCurrentWidget(self.grid if shown else self.no_match if self._entries else self.empty)

    # --- atleti ------------------------------------------------------------------------
    def selected_athlete(self) -> str | None:
        """Atleta scelto nella colonna (None = Tutti)."""
        return self._athlete

    def _athlete_changed(self, cur: QListWidgetItem | None, _prev) -> None:
        if self._filling or cur is None:
            return
        self._athlete = cur.data(_NAME) or None
        self._apply()

    def _move_to_athlete(self, folders: list[str], name: str) -> None:
        """Schede trascinate su un atleta: le alzate passano a lui (le cartelle si spostano di conseguenza)."""
        cat = self.catalog
        if cat is None:
            return
        by_folder = {str(e.folder): e for e in self._entries}
        done, errors = 0, []
        for f in folders:
            e = by_folder.get(f)
            if e is None or e.athlete.casefold() == name.casefold():
                continue
            try:
                cat.update(e, athlete=name)
                done += 1
            except (OSError, ValueError) as exc:
                errors.append(str(exc))
        self.refresh()
        if errors:
            self.message.emit(f"Non spostata: {errors[0]}")
        elif done:
            self.message.emit(f"Spostate {done} alzate a {name}." if done > 1 else f"Alzata spostata a {name}.")

    def _athlete_menu(self, pos: QPoint) -> None:
        it = self.athletes.itemAt(pos)
        name = it.data(_NAME) if it else ""
        if not name or is_uncategorized(name):
            return
        m = QMenu(self)
        m.addAction("Rinomina", lambda: self._start_rename(it))
        merge = m.addMenu("Unisci in")
        for other in self.catalog.athletes():
            if other != name:
                n = len(self.catalog.entries(athlete=name))
                merge.addAction(f"{other}  ({n} alzate da spostare)", lambda o=other: self._rename(name, o))
        merge.setEnabled(not merge.isEmpty())
        m.addAction("Elimina", lambda: self._delete_athlete(name))
        m.exec(self.athletes.viewport().mapToGlobal(pos))

    def _start_rename(self, it: QListWidgetItem) -> None:
        name = it.data(_NAME)
        self.message.emit(f"Rinomina «{name}»: verranno aggiornate {len(self.catalog.entries(athlete=name))} alzate. Invio per confermare.")
        self._filling = True
        it.setText(name)
        it.setFlags(it.flags() | Qt.ItemFlag.ItemIsEditable)
        self._filling = False
        self.athletes.editItem(it)

    def _renamed(self, it: QListWidgetItem) -> None:
        if self._filling:
            return
        old, new = it.data(_NAME), it.text().strip()
        if old and new and new != old:
            self._rename(old, new)
        else:
            self.refresh()

    def _rename(self, old: str, new: str) -> None:
        try:
            n = len(self.catalog.entries(athlete=old))
            got = self.catalog.rename_athlete(old, new)
            self.message.emit(f"«{old}» → «{got}»: aggiornate {n} alzate.")
            if self._athlete == old:
                self._athlete = got
        except (OSError, ValueError) as exc:
            self.message.emit(str(exc))
        self.refresh()

    def _delete_athlete(self, name: str) -> None:
        try:
            self.catalog.remove_athlete(name)
        except (OSError, ValueError) as exc:
            self.message.emit(str(exc))
        self.refresh()

    def _toggle_new(self) -> None:
        self.new_name.setVisible(not self.new_name.isVisible())
        if self.new_name.isVisible():
            self.new_name.setFocus()

    def _create_athlete(self) -> None:
        try:
            self._athlete = self.catalog.add_athlete(self.new_name.text())
        except (OSError, ValueError) as exc:
            self.message.emit(str(exc))
            return
        self.new_name.clear()
        self.new_name.hide()
        self.refresh()

    def _merge_legacy(self) -> None:
        n = self.catalog.merge_legacy()
        self.message.emit(f"Unite {n} alzate in «{UNCATEGORIZED}».")
        self.refresh()

    # --- apertura e trascinamento ------------------------------------------------------
    def open_entry(self, e: LiftEntry) -> None:
        if not e.video_path.is_file():
            self.message.emit(f"Video mancante: {e.video_path}")
            return
        self.open_requested.emit(str(e.video_path))

    def dragEnterEvent(self, ev) -> None:
        if ev.mimeData().hasUrls() and video_files(ev.mimeData().urls()):
            ev.acceptProposedAction()

    def dropEvent(self, ev) -> None:
        files = video_files(ev.mimeData().urls())
        if files:
            self.import_requested.emit(files)
