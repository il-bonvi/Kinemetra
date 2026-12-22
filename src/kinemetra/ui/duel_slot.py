"""Un lato del confronto (A o B): scelta del video dal catalogo, rep, immagine."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QStackedWidget, QVBoxLayout, QWidget)

from kinemetra.compare import Lift
from kinemetra.reps import RepList
from kinemetra.superpose import rep_lift
from kinemetra.ui import thumbs
from kinemetra.ui.kit import Button, Chip, FlowLayout
from kinemetra.ui.video_view import VideoView


@dataclass
class Choice:
    """Un video del catalogo da proporre."""

    path: str
    title: str
    analyzed: bool
    folder: Path | None = None


class DuelSlot(QFrame):
    chosen = Signal(str)      # percorso del video scelto
    changed = Signal()        # rep scelta o video tolto

    def __init__(self, tag: str, color: str, parent=None) -> None:
        super().__init__(parent)
        self.tag, self.color = tag, color
        self.full: Lift | None = None       # tutto il video
        self.reps = RepList()
        self.rep: int | None = None         # None = video intero
        self.path: Path | None = None       # video di lavoro
        self.source = ""                    # percorso scelto (per ricaricare)
        self.titles: dict[str, str] = {}    # percorso -> «Atleta · data · alzata»
        head = QHBoxLayout()
        head.addWidget(QLabel(f"<b style='color:{color}; font-size:18px'>{tag}</b>"))
        self.title = QLabel("Scegli un video")
        self.title.setMinimumWidth(80)
        head.addWidget(self.title, 1)
        self.change = Button("Cambia video", "secondary")
        self.change.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.change.clicked.connect(lambda _c=False: self.show_picker())
        head.addWidget(self.change)
        self.rep_row = QWidget()
        self._chips_lay = FlowLayout(gap=4)
        self.rep_row.setLayout(self._chips_lay)
        self.chips: list[Chip] = []
        # pagina 0: elenco del catalogo; pagina 1: immagine
        picker = QWidget()
        pl = QVBoxLayout(picker)
        pl.setContentsMargins(0, 0, 0, 0)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Cerca atleta, alzata, data…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _t: self._filter())
        self.list = QListWidget()
        self.list.setIconSize(QSize(96, 54))
        self.list.setSpacing(2)
        self.list.itemClicked.connect(self._picked)
        self.list.itemActivated.connect(self._picked)
        pl.addWidget(self.search)
        pl.addWidget(self.list, 1)
        self.view = VideoView()
        self.view.setMinimumSize(260, 180)
        self.view.setAcceptDrops(False)
        self.pages = QStackedWidget()
        self.pages.addWidget(picker)
        self.pages.addWidget(self.view)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(head)
        lay.addWidget(self.rep_row)
        lay.addWidget(self.pages, 1)
        thumbs.shared().ready.connect(self._thumb)
        self.show_picker()

    # --- scelta del video ------------------------------------------------------------------
    def set_choices(self, choices: list[Choice]) -> None:
        self.list.clear()
        self.titles = {c.path: c.title for c in choices}
        for c in choices:
            item = QListWidgetItem(c.title if c.analyzed else f"{c.title}\nda analizzare")
            item.setData(Qt.ItemDataRole.UserRole, c.path)
            item.setSizeHint(QSize(0, 62))
            if not c.analyzed:
                item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.list.addItem(item)
            if c.folder is not None:
                thumbs.shared().request(c.path, Path(c.path), c.folder / thumbs.NAME)
        if not choices:
            item = QListWidgetItem("Nessun video nel catalogo.")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.list.addItem(item)
        self._filter()

    def _thumb(self, key: str, image) -> None:
        if image.isNull():
            return
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.ItemDataRole.UserRole) == key:
                self.list.item(i).setIcon(QIcon(QPixmap.fromImage(image)))

    def _filter(self) -> None:
        words = self.search.text().casefold().split()
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(not all(w in item.text().casefold() for w in words))

    def _picked(self, item: QListWidgetItem) -> None:
        path = item.data(Qt.ItemDataRole.UserRole)
        if path and item.flags() & Qt.ItemFlag.ItemIsEnabled:
            self.chosen.emit(path)

    def show_picker(self) -> None:
        self.pages.setCurrentIndex(0)
        self.rep_row.hide()
        self.change.hide()
        self.title.setText("Scegli un video")
        self.full = self.path = None
        self.source = ""
        self.changed.emit()

    # --- video caricato --------------------------------------------------------------------
    def set_loaded(self, source: str, title: str, lift: Lift, working: Path, reps: RepList,
                   rep: int | None = 0) -> None:
        self.source, self.path, self.full, self.reps = source, Path(working), lift, reps
        self.title.setText(title)
        self.title.setToolTip(title)
        for c in self.chips:
            self._chips_lay.removeWidget(c)
            c.hide()
            c.deleteLater()
        self.chips = []
        labels = [("Video intero", None)] + [(f"Rep {i + 1}", i) for i in range(len(reps))]
        for text, index in labels:
            chip = Chip(text)
            chip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            chip.clicked.connect(lambda _c=False, k=index: self.select_rep(k))
            self._chips_lay.addWidget(chip)
            self.chips.append(chip)
        self.pages.setCurrentIndex(1)
        self.rep_row.show()
        self.change.show()
        self.select_rep(rep if rep is not None and rep < len(reps) else None)

    def select_rep(self, index: int | None) -> None:
        self.rep = index
        for k, chip in enumerate(self.chips):
            chip.setChecked(k == (0 if index is None else index + 1))
        self.changed.emit()

    def lift(self) -> Lift | None:
        """L'alzata scelta: la rep, o tutto il video."""
        if self.full is None:
            return None
        if self.rep is None:
            return self.full
        return rep_lift(self.full, self.reps[self.rep], f"{self.full.label} · rep {self.rep + 1}")
