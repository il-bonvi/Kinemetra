"""Elenco dei punti e delle linee nascosti cliccando sul video, con «Mostra» per ognuno."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from kinemetra.ui.appearance_colors import bone_label
from kinemetra.ui.element_popup import point_label


class HiddenList(QWidget):
    show_requested = Signal(str, str)  # ("point"|"bone", chiave)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self.setVisible(False)

    def set_items(self, bones: list[str], points: list[str]) -> None:
        while self._lay.count():
            w = self._lay.takeAt(0).widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()               # sicuro anche se arriva dal clic su «Mostra»
        items = [("bone", k, "Linea " + bone_label(*k.split("|"))) for k in bones] + \
                [("point", k, "Punto " + point_label(k)) for k in points]
        self.setVisible(bool(items))
        if not items:
            return
        self._lay.addWidget(QLabel("Elementi nascosti"))
        for kind, key, text in items:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.addWidget(QLabel(text), 1)
            b = QPushButton("Mostra")
            b.clicked.connect(lambda _=False, k=kind, c=key: self.show_requested.emit(k, c))
            h.addWidget(b)
            self._lay.addWidget(row)
