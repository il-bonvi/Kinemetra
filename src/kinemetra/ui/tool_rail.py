"""Rail di strumenti: una colonna di icone sul bordo sinistro dell'editor. Ogni strumento è una modalità
di lavoro (Tagli, Analisi, Correggi, Bilanciere, Aspetto); un clic sull'icona attiva la richiude."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QPushButton, QVBoxLayout

from kinemetra.ui import icons
from kinemetra.ui.kit.button import set_variant


class ToolRail(QFrame):
    picked = Signal(int)                      # indice dello strumento; -1 = chiudi il pannello

    def __init__(self, tools: list[tuple[str, str, str]], parent=None) -> None:
        """`tools`: (nome dell'icona, nome, scorciatoia) per ciascuno."""
        super().__init__(parent)
        self.setObjectName("ToolRail")
        self.setFixedWidth(60)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(7, 10, 7, 10)
        lay.setSpacing(6)
        self.buttons: list[QPushButton] = []
        for i, (icon_name, name, keys) in enumerate(tools):
            b = QPushButton()
            b.setIcon(icons.icon(icon_name, 28))
            b.setIconSize(QSize(28, 28))
            b.setFixedSize(46, 46)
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
