"""Rail di strumenti: una colonna di icone sul bordo sinistro dell'editor. Ogni strumento è una modalità
di lavoro (Tagli, Analisi, Correggi, Bilanciere, Aspetto); un clic sull'icona attiva la richiude."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QPushButton, QVBoxLayout

from kinemetra.ui.kit.button import set_variant


class ToolRail(QFrame):
    picked = Signal(int)                      # indice dello strumento; -1 = chiudi il pannello

    def __init__(self, tools: list[tuple[str, str, str]], parent=None) -> None:
        """`tools`: (glifo, nome, scorciatoia) per ciascuno."""
        super().__init__(parent)
        self.setObjectName("ToolRail")
        self.setFixedWidth(46)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 8, 6, 8)
        lay.setSpacing(4)
        self.buttons: list[QPushButton] = []
        for i, (glyph, name, keys) in enumerate(tools):
            b = QPushButton(glyph)
            set_variant(b, "icon")
            b.setCheckable(True)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setToolTip(f"{name} ({keys})" if keys else name)
            b.setAccessibleName(name)
            b.clicked.connect(lambda checked, k=i: self.picked.emit(k if checked else -1))
            lay.addWidget(b)
            self.buttons.append(b)
        lay.addStretch(1)

    def set_current(self, index: int) -> None:
        for i, b in enumerate(self.buttons):
            b.setChecked(i == index)
