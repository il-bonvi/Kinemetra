"""Barra di importazione non modale: una riga per video, in basso; il resto dell'app resta usabile.

Serve a importare (video nuovi, o aperti da fuori catalogo) e, con `begin_edit`, a modificare o spostare
alzate già nel catalogo. Un solo bottone primario; copia/sposta sta in un menu secondario."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QSettings, Signal
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu, QScrollArea, QToolButton, QVBoxLayout, QWidget

from kinemetra.catalog import Catalog, LiftEntry, is_uncategorized
from kinemetra.ui.import_row import DayField, ImportRow
from kinemetra.ui.kit import Button, Picker
from kinemetra.ui.theme import motion
from kinemetra.ui.workers import Worker

_FREE = 16777215          # QWIDGETSIZE_MAX
_KEY_ATHLETE, _KEY_LIFT, _KEY_MOVE = "import_athlete", "import_lift", "import_move"


def _cfg() -> QSettings:
    return QSettings("Kinemetra", "Kinemetra")


class ImportBar(QFrame):
    imported = Signal(list)              # le voci create
    edited = Signal(list)                # le voci modificate

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ImportBar")
        self.catalog: Catalog | None = None
        self.rows: list[ImportRow] = []
        self._then: Callable[[str], None] | None = None
        self._edit = False
        self._worker: Worker | None = None
        self.title = QLabel()
        self.title.setObjectName("PanelTitle")
        self.header = QWidget()                       # «Applica a tutti»
        hl = QHBoxLayout(self.header)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(8)
        self.all_label = QLabel("Applica a tutti")
        self.all_label.setObjectName("Muted")
        self.all_label.setFixedWidth(56 + 110 + 16)
        self.all_athlete, self.all_lift, self.all_day = Picker("Atleta"), Picker("Alzata"), DayField()
        for w, stretch in ((self.all_label, 0), (self.all_athlete, 3), (self.all_lift, 3), (self.all_day, 0)):
            hl.addWidget(w, stretch)
        hl.addSpacing(84 + 8)
        self.rows_host = QWidget()
        self.rows_lay = QVBoxLayout(self.rows_host)
        self.rows_lay.setContentsMargins(0, 0, 0, 0)
        self.rows_lay.setSpacing(0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidget(self.rows_host)
        self.status = QLabel()
        self.status.setObjectName("Muted")
        self.mode_btn = QToolButton()
        self.mode_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.mode_btn)
        group = QActionGroup(menu)
        self.copy_act, self.move_act = QAction("Copia i video nel catalogo", menu), QAction("Sposta i video nel catalogo", menu)
        for a in (self.copy_act, self.move_act):
            a.setCheckable(True)
            group.addAction(a)
            menu.addAction(a)
        self.copy_act.triggered.connect(lambda: self._set_move(False))
        self.move_act.triggered.connect(lambda: self._set_move(True))
        self.mode_btn.setMenu(menu)
        self.cancel_btn = Button("Annulla", "ghost")
        self.go_btn = Button("Importa", "primary")
        self.cancel_btn.clicked.connect(lambda _c=False: self.close_bar())
        self.go_btn.clicked.connect(lambda _c=False: self._go())
        foot = QHBoxLayout()
        foot.addWidget(self.status, 1)
        foot.addWidget(self.mode_btn)
        foot.addWidget(self.cancel_btn)
        foot.addWidget(self.go_btn)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(6)
        lay.addWidget(self.title)
        lay.addWidget(self.header)
        lay.addWidget(self.scroll, 1)
        lay.addLayout(foot)
        self.all_athlete.changed.connect(lambda v: self._apply_all("athlete", v))
        self.all_lift.changed.connect(lambda v: self._apply_all("lift", v))
        self.all_day.edit.dateChanged.connect(lambda *_: self._apply_all("day", None))
        self.all_day.none.toggled.connect(lambda *_: self._apply_all("day", None))
        self._set_move(bool(_cfg().value(_KEY_MOVE, False, type=bool)), save=False)
        self.hide()

    # --- apertura ----------------------------------------------------------------------
    def begin(self, catalog: Catalog, paths: list[str], then: Callable[[str], None] | None = None,
              *, athlete: str | None = None) -> None:
        """Importa `paths`; con `then`, a importazione riuscita di un solo video lo restituisce (per aprirlo).

        `athlete`: quello scelto in Libreria; None = l'ultimo con cui hai importato."""
        self._open(catalog, [ImportRow(catalog, source=p) for p in paths], edit=False, then=then)
        cfg = _cfg()
        who = str(cfg.value(_KEY_ATHLETE, "")) if athlete is None else athlete
        for r in self.rows:
            r.athlete.set_value(who)
            r.lift.set_value(str(cfg.value(_KEY_LIFT, "")))
        self._sync_header_from_first()
        n = len(paths)
        self.title.setText("Metti il video nel catalogo" if n == 1 else f"Importa {n} video")

    def begin_edit(self, catalog: Catalog, entries: list[LiftEntry]) -> None:
        """Modifica (o sposta, con più alzate) voci già nel catalogo."""
        self._open(catalog, [ImportRow(catalog, entry=e) for e in entries], edit=True, then=None)
        self._sync_header_from_first()
        self.title.setText("Modifica l'alzata" if len(entries) == 1 else f"Sposta o modifica {len(entries)} alzate")

    def _open(self, catalog, rows, *, edit: bool, then) -> None:
        self._clear()
        self.catalog, self._edit, self._then = catalog, edit, then
        self.rows = rows
        for r in rows:
            self.rows_lay.addWidget(r)
        self.rows_lay.addStretch(1)
        self.header.setVisible(len(rows) > 1)
        self.mode_btn.setVisible(not edit)
        self.go_btn.setText("Salva" if edit else "Importa")
        self.status.clear()
        self.go_btn.setEnabled(True)
        self.cancel_btn.setEnabled(True)
        self.scroll.setFixedHeight(min(264, 52 * len(rows) + 4))
        self._reveal()

    def _clear(self) -> None:
        while self.rows_lay.count():
            it = self.rows_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.rows = []

    def _reveal(self) -> None:
        if self.isVisible():
            return
        self.setMaximumHeight(0)
        self.show()
        self._anim = motion.animate(self, b"maximumHeight", 0, max(160, self.sizeHint().height()),
                                    finished=lambda: self.setMaximumHeight(_FREE))

    def close_bar(self) -> None:
        if self._worker is not None:
            return                                  # sta copiando: si aspetta la fine
        self._clear()
        self.hide()

    def active(self) -> bool:
        return self.isVisible() and bool(self.rows)

    # --- lotto -------------------------------------------------------------------------
    def _sync_header_from_first(self) -> None:
        if not self.rows:
            return
        first = self.rows[0]
        for w in (self.all_athlete, self.all_lift, self.all_day):
            w.blockSignals(True)
        self.all_athlete.set_value(first.athlete.value())
        self.all_lift.set_value(first.lift.value())
        self.all_day.set_value(first.day.value())
        for w in (self.all_athlete, self.all_lift, self.all_day):
            w.blockSignals(False)
        for p, items in ((self.all_athlete, self.catalog.athletes()), (self.all_lift, self.catalog.lifts())):
            p.set_items(items)

    def _apply_all(self, what: str, value) -> None:
        for r in self.rows:
            if what == "athlete":
                r.athlete.set_value(value)
            elif what == "lift":
                r.lift.set_value(value)
            else:
                r.day.set_value(self.all_day.value())

    def _set_move(self, move: bool, save: bool = True) -> None:
        (self.move_act if move else self.copy_act).setChecked(True)
        self.mode_btn.setText("Sposta ▾" if move else "Copia ▾")
        if save:
            _cfg().setValue(_KEY_MOVE, move)

    # --- esecuzione --------------------------------------------------------------------
    def _go(self) -> None:
        if self._worker is not None or not self.rows or self.catalog is None:
            return
        (self._apply_edit if self._edit else self._start_import)()

    def _busy(self, on: bool, text: str = "") -> None:
        self.go_btn.setEnabled(not on)
        self.cancel_btn.setEnabled(not on)
        self.status.setText(text)

    def _start_import(self) -> None:
        cat, move = self.catalog, self.move_act.isChecked()
        todo = [(r, r.source, r.values()) for r in self.rows]
        for r, *_ in todo:
            r.show_error("")

        def job(report):
            out = []
            for i, (row, src, vals) in enumerate(todo, 1):
                report(f"Importo {i}/{len(todo)}…", (i - 1) / len(todo))
                try:
                    out.append((row, cat.add(src, move=move, **vals), ""))
                except (OSError, ValueError) as exc:
                    out.append((row, None, str(exc)))
            return out

        self._busy(True, f"Importo {len(todo)} video…")
        w = self._worker = Worker(job, self)
        w.progress.connect(lambda text, _f: self.status.setText(text))
        w.done.connect(self._imported)
        w.failed.connect(lambda msg: self._imported([(r, None, msg) for r, *_ in todo]))
        w.start()

    def _imported(self, results) -> None:
        w, self._worker = self._worker, None
        if w:
            w.wait()
            w.deleteLater()
        done = [e for _r, e, _m in results if e is not None]
        for row, entry, msg in results:
            if entry is not None:
                self.rows.remove(row)
                row.deleteLater()
            else:
                row.show_error(msg or "Non riuscito.")
        if done:
            cfg = _cfg()
            cfg.setValue(_KEY_ATHLETE, "" if done[-1].athlete.casefold() == "uncategorized" else done[-1].athlete)
            cfg.setValue(_KEY_LIFT, "" if done[-1].lift.casefold() == "uncategorized" else done[-1].lift)
            self.imported.emit(done)
        if self.rows:
            self._busy(False, f"{len(done)} importati, {len(self.rows)} da rivedere: la causa è sotto ogni riga.")
            return
        self._busy(False)
        then, self._then = self._then, None
        self.close_bar()
        if then and len(done) == 1:
            then(str(done[0].video_path))

    def _apply_edit(self) -> None:
        saved, failed = [], 0
        for r in list(self.rows):
            r.show_error("")
            vals = r.values()
            for key in ("athlete", "lift"):          # «Senza categoria» resta com'è finché non la unisci
                if is_uncategorized(vals[key]) and is_uncategorized(getattr(r.entry, key)):
                    vals[key] = None
            try:
                e = self.catalog.update(r.entry, **vals)
            except (OSError, ValueError) as exc:
                r.show_error(str(exc))
                failed += 1
                continue
            saved.append(e)
            self.rows.remove(r)
            r.deleteLater()
        if saved:
            self.edited.emit(saved)
        if failed:
            self.status.setText(f"{len(saved)} salvate, {failed} no: la causa è sotto la riga.")
            return
        self.close_bar()
