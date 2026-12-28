"""Un riquadro del confronto (A, B, C…): scelta del video dal catalogo, rep, immagine."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget

from kinemetra.compare import Lift
from kinemetra.reps import RepList
from kinemetra.superpose import rep_lift
from kinemetra.ui.compare_plot import COLOR_A, COLOR_B
from kinemetra.ui.duel_bar import bar_track
from kinemetra.ui.duel_picker import Choice, VideoPicker
from kinemetra.ui.kit import Button, Chip, FlowLayout
from kinemetra.ui.video_view import VideoView


COLORS = (COLOR_A, COLOR_B, "#5fd35f", "#e86bd6", "#ffe14d", "#4fd8d0", "#ff6b6b", "#a78bfa")
NARROW = 560            # sotto questa larghezza le rep vanno su una riga loro


def identity(index: int) -> tuple[str, str]:
    """Sigla e colore del riquadro numero `index`: A, B, C… poi A2, B2…"""
    round_, letter = divmod(index, 26)
    return f"{chr(65 + letter)}{round_ + 1 if round_ else ''}", COLORS[index % len(COLORS)]


class DuelSlot(QFrame):
    chosen = Signal(str)      # percorso del video scelto
    changed = Signal()        # rep scelta o video tolto
    reference_requested = Signal()
    remove_requested = Signal()
    layer_toggled = Signal()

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
        self.tag_btn = QPushButton()
        self.tag_btn.setFlat(True)
        self.tag_btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)     # mai schiacciata
        self.tag_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tag_btn.clicked.connect(lambda _c=False: self.reference_requested.emit())
        head.addWidget(self.tag_btn)
        self.title = QLabel("Scegli un video")
        self.title.setMinimumWidth(60)
        head.addWidget(self.title, 0)
        self.rep_row = QWidget()
        self._chips_lay = FlowLayout(gap=4)
        self.rep_row.setLayout(self._chips_lay)
        self.chips: list[Chip] = []
        head.addSpacing(8)
        head.addWidget(self.rep_row, 1)              # stessa riga del titolo: i video restano alti
        head.addStretch(0)
        self.layer = Chip("Sovrapponi", checked=True)
        self.layer.setToolTip("Mostra questo scheletro tra i sovrapposti")
        self.layer.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.layer.toggled.connect(lambda _on: self.layer_toggled.emit())
        self.layer.hide()
        head.addWidget(self.layer)
        self.change = Button("Cambia video", "secondary")
        self.change.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.change.clicked.connect(lambda _c=False: self.show_picker())
        head.addWidget(self.change)
        self.remove = Button("✕", "secondary", tip="Togli questo riquadro dal confronto")
        self.remove.setStyleSheet("QPushButton { min-width: 0; padding-left: 8px; padding-right: 8px; }")
        self.remove.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.remove.clicked.connect(lambda _c=False: self.remove_requested.emit())
        self.remove.hide()
        head.addWidget(self.remove)
        self._head, self._narrow = head, False
        self.is_reference = False
        # pagina 0: scelta dal catalogo; pagina 1: immagine
        self.picker = VideoPicker()
        self.picker.chosen.connect(self.chosen)
        self.view = VideoView()
        self.view.setMinimumSize(120, 80)
        self.view.setAcceptDrops(False)
        self.pages = QStackedWidget()
        self.pages.addWidget(self.picker)
        self.pages.addWidget(self.view)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addLayout(head)
        lay.addWidget(self.pages, 1)
        self.set_identity(tag, color)
        self.show_picker()

    # --- sigla e ruolo ---------------------------------------------------------------------
    def set_identity(self, tag: str, color: str) -> None:
        self.tag, self.color = tag, color
        if self.full is not None:
            self.full.label = f"{tag}: {self.title.text()}"
        self._tag_text()

    def set_role(self, reference: bool, removable: bool) -> None:
        self.is_reference = reference
        self.remove.setVisible(removable)
        self._tag_text()

    def _tag_text(self) -> None:
        ref = self.is_reference
        self.tag_btn.setText(f"{self.tag} · rif." if ref else self.tag)
        self.tag_btn.setStyleSheet(f"QPushButton {{ color: {self.color}; font-size: 18px; font-weight: 700; "
                                   "border: none; padding: 0 4px; min-width: 0; }")
        self.tag_btn.setToolTip("È il riferimento: le differenze sono rispetto a questo" if ref else
                                f"Clic: usa {self.tag} come riferimento")

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        narrow = self.width() < NARROW
        if narrow != self._narrow:                      # le rep cambiano riga
            self._narrow = narrow
            self.change.setText("Cambia" if narrow else "Cambia video")
            self.change.setStyleSheet("QPushButton { min-width: 0; padding-left: 8px; padding-right: 8px; }"
                                      if narrow else "")
            self.title.setMinimumWidth(20 if narrow else 60)
            self.title.setSizePolicy(QSizePolicy.Policy.Ignored if narrow else QSizePolicy.Policy.Preferred,
                                     QSizePolicy.Policy.Preferred)
            self._head.setStretch(1, 1 if narrow else 0)
            if narrow:
                self._head.removeWidget(self.rep_row)
                self.layout().insertWidget(1, self.rep_row)
            else:
                self.layout().removeWidget(self.rep_row)
                self._head.insertWidget(3, self.rep_row, 1)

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
