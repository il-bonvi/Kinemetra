"""Testata del Confronto: titolo, modi di vista e di tempo, opzioni (ricordate tra una sessione e l'altra)."""

from __future__ import annotations

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel

from kinemetra.ui.kit import Chip


def chip(text: str, tip: str = "", checked: bool = False) -> Chip:
    c = Chip(text, checked=checked)
    c.setToolTip(tip)
    c.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return c


class DuelHeader(QHBoxLayout):
    def __init__(self) -> None:
        super().__init__()
        self.side_chip = chip("Affiancati", checked=True)
        self.over_chip = chip("Sovrapposti", "Solo scheletro, caviglie allineate")
        self.real_chip = chip("Tempo reale", "Partono insieme e ognuna dura quanto dura", True)
        self.pct_chip = chip("0–100 %", "Inizio e fine coincidono, qualunque sia la durata")
        self.keys_chip = chip("Punti chiave", "Fondo, lockout… coincidono (si segnano nel video con K)")
        for pair in ((self.side_chip, self.over_chip), (self.real_chip, self.pct_chip, self.keys_chip)):
            group = QButtonGroup(self)
            for c in pair:
                group.addButton(c)
        self.video_chip = chip("Video", "Mostra il video sotto lo scheletro (solo affiancati)", True)
        self.far_chip = chip("Due lati", "Disegna anche il lato lontano dalla camera")
        saved = QSettings("Kinemetra", "Kinemetra")
        self.gonio_chip = chip("Goniometri", "Sui video (affiancati): gli angoli scelti nel grafico",
                                saved.value("duel/gonio", False, type=bool))
        self.video_chip.setChecked(saved.value("duel/video", True, type=bool))
        self.addWidget(QLabel("<span style='font-size:20px; font-weight:600'>Confronto</span>"))
        self.addSpacing(8)
        self.add_btn = chip("+ Video", "Aggiungi un video al confronto: C, D… quanti ne vuoi")
        self.add_btn.setCheckable(False)
        self.addWidget(self.add_btn)
        self.addSpacing(8)
        for w in (self.side_chip, self.over_chip):
            self.addWidget(w)
        self.addSpacing(16)
        for w in (self.real_chip, self.pct_chip, self.keys_chip):
            self.addWidget(w)
        self.addStretch(1)
        self.skeleton_btn = chip("Scheletro ▾", "Parti, linee e punti di tutti i video (salvati in ogni video)")
        self.skeleton_btn.setCheckable(False)
        self.addWidget(self.skeleton_btn)
        self.bar_btn = chip("Traiettoria ▾", "Traiettoria del bilanciere e disco, dai dischi disegnati")
        self.bar_btn.setCheckable(False)
        self.addWidget(self.bar_btn)
        self.trail_btn = chip("Scie ▾", "Percorso di anca, spalla e ginocchio di ogni video")
        self.trail_btn.setCheckable(False)
        self.addWidget(self.trail_btn)
        self.metrics_chip = chip("Metriche", "Tabella dei valori e delle differenze dal riferimento, con esportazione CSV",
                                 saved.value("duel/metrics", False, type=bool))
        self.addWidget(self.metrics_chip)
        self.addWidget(self.gonio_chip)
        self.addWidget(self.video_chip)
        self.addWidget(self.far_chip)
