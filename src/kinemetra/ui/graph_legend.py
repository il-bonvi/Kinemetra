"""Righe di pulsanti per accendere e spegnere gli angoli: legenda sul grafico e lista in Aspetto."""

from __future__ import annotations

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from kinemetra.ui.kit import Chip, FlowLayout


class ChipRow(QWidget):
    """Un pulsante per curva, colorato come la curva; cliccandolo la curva si accende o si spegne."""

    toggled = Signal(str, bool)            # curva, accesa

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._empty = QLabel("")
        self._empty.setObjectName("Muted")
        self._empty.setWordWrap(True)
        self._empty.hide()
        outer.addWidget(self._empty)
        self._lay = FlowLayout(gap=4)
        self._lay.setContentsMargins(0, 0, 0, 0)
        outer.addLayout(self._lay)
        self._chips: list[Chip] = []

    def set_empty_text(self, text: str) -> None:
        self._empty.setText(text)
        self._empty.setVisible(bool(text) and not self._chips)

    def set_curves(self, colors: dict[str, str], visible: set[str]) -> None:
        for c in self._chips:
            self._lay.removeWidget(c)
            c.deleteLater()
        self._chips = []
        for k, color in colors.items():
            chip = Chip(k, checked=k in visible)
            chip.setStyleSheet(f"QPushButton:checked {{ border-color: {color}; color: {color}; }}")
            chip.setToolTip("Mostra o nascondi questo angolo")
            chip.toggled.connect(lambda on, key=k: QTimer.singleShot(0, lambda: self.toggled.emit(key, on)))
            self._lay.addWidget(chip)
            self._chips.append(chip)
        self._empty.setVisible(bool(self._empty.text()) and not self._chips)


class GraphLegend(ChipRow):
    """La stessa riga, sovrapposta in alto nel grafico."""

    def set_curves(self, colors: dict[str, str], visible: set[str]) -> None:
        super().set_curves(colors, visible)
        self.setVisible(bool(self._chips))
        self.place()

    def place(self) -> None:
        p = self.parentWidget()
        if p is None:
            return
        w = max(120, p.width() - 80)
        self.setFixedWidth(w)
        self.setFixedHeight(max(24, self.layout().heightForWidth(w)))
        self.move(60, 4)
        self.raise_()
