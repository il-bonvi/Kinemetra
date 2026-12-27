"""Un lato del confronto (A o B): scelta del video dal catalogo, rep, immagine."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QStackedWidget, QVBoxLayout, QWidget

from kinemetra.compare import Lift
from kinemetra.reps import RepList
from kinemetra.superpose import rep_lift
from kinemetra.ui.duel_bar import bar_track
from kinemetra.ui.duel_picker import Choice, VideoPicker
from kinemetra.ui.kit import Button, Chip, FlowLayout
from kinemetra.ui.video_view import VideoView


class DuelSlot(QFrame):
    chosen = Signal(str)      # percorso del video scelto
    changed = Signal()        # rep scelta o video tolto

    def __init__(self, tag: str, color: str, parent=None) -> None:
        super().__init__(parent)
        self.tag, self.color = tag, color
        self.full: Lift | None = None       # tutto il video
        self.reps = RepList()
        self.track = None                  # traiettoria del bilanciere (dischi disegnati)
        self.rep: int | None = None         # None = video intero
        self.path: Path | None = None       # video di lavoro
        self.source = ""                    # percorso scelto (per ricaricare)
        self.titles: dict[str, str] = {}    # percorso -> «Atleta · data · alzata»
        head = QHBoxLayout()
        head.addWidget(QLabel(f"<b style='color:{color}; font-size:18px'>{tag}</b>"))
        self.title = QLabel("Scegli un video")
        self.title.setMinimumWidth(80)
        head.addWidget(self.title)
        self.rep_row = QWidget()
        self._chips_lay = FlowLayout(gap=4)
        self.rep_row.setLayout(self._chips_lay)
        self.chips: list[Chip] = []
        head.addSpacing(8)
        head.addWidget(self.rep_row, 1)              # stessa riga del titolo: i video restano alti
        head.addStretch(0)
        self.change = Button("Cambia video", "secondary")
        self.change.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.change.clicked.connect(lambda _c=False: self.show_picker())
        head.addWidget(self.change)
        # pagina 0: scelta dal catalogo; pagina 1: immagine
        self.picker = VideoPicker()
        self.picker.chosen.connect(self.chosen)
        self.view = VideoView()
        self.view.setMinimumSize(260, 180)
        self.view.setAcceptDrops(False)
        self.pages = QStackedWidget()
        self.pages.addWidget(self.picker)
        self.pages.addWidget(self.view)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addLayout(head)
        lay.addWidget(self.pages, 1)
        self.show_picker()

    # --- scelta del video ------------------------------------------------------------------
    def set_choices(self, choices: list[Choice]) -> None:
        self.titles = {c.path: c.title for c in choices}
        self.picker.set_choices(choices)

    def show_picker(self) -> None:
        self.pages.setCurrentIndex(0)
        self.rep_row.hide()
        self.change.hide()
        self.title.setText("Scegli un video")
        self.full = self.path = self.track = None
        self.source = ""
        self.changed.emit()

    # --- video caricato --------------------------------------------------------------------
    def set_loaded(self, source: str, title: str, lift: Lift, working: Path, reps: RepList,
                   rep: int | None = 0) -> None:
        self.source, self.path, self.full, self.reps = source, Path(working), lift, reps
        self.track = None if lift.points is None else bar_track(self.path, lift.fps, len(lift.points), reps)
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
            lift = self.full
        else:
            lift = rep_lift(self.full, self.reps[self.rep], f"{self.full.label} · rep {self.rep + 1}")
        keys = self.reps.keys_in(lift.start, lift.end)
        return replace(lift, keys=keys, key_names=[self.reps.names[k] for k in keys])
