"""Fa sì che un pannello si restringa invece di tagliarsi: etichette lunghe a capo, combo che non chiedono
la larghezza del testo più lungo, righe di pulsanti che possono stringersi."""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QLabel, QSizePolicy, QWidget


def shrinkable(root: QWidget) -> None:
    for w in root.findChildren(QWidget):
        if isinstance(w, QLabel) and not w.pixmap() and w.objectName() != "PanelTitle":
            w.setWordWrap(True)
            w.setSizePolicy(QSizePolicy.Policy.Preferred,
                            QSizePolicy.Policy.Minimum)
            w.setMinimumWidth(1)
        elif isinstance(w, QComboBox):
            w.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            w.setMinimumContentsLength(8)
