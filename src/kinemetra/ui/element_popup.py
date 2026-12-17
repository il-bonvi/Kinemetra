"""Finestrella per ritoccare un punto o una linea cliccati sul video (colore, spessore, nascondi)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import (QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout)

from kinemetra.ui.appearance_colors import _IT, bone_label
from kinemetra.ui.color_button import ColorButton


def point_label(name: str) -> str:
    side = " sx" if name.startswith("l_") else " dx" if name.startswith("r_") else ""
    base = name[2:] if side else name
    return _IT.get(base, base.replace("_", " ")) + side


def _hex(rgb: tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % rgb


class ElementDialog(QDialog):
    """Non modale: si lascia aperta mentre si guarda il video; i cambi si vedono subito."""

    def __init__(self, ap, style, kind: str, key: str, parent=None) -> None:
        super().__init__(parent, Qt.WindowType.Tool)
        self.ap, self.kind, self.key = ap, kind, key
        if kind == "bone":
            a, b = key.split("|")
            self.setWindowTitle("Linea " + bone_label(a, b))
            color, size, lo = _hex(style.bone_rgb(a, b)), style.width_of(a, b), 0.5
            size_label = "Spessore"
        else:
            self.setWindowTitle("Punto " + point_label(key))
            color, size, lo = _hex(style.point_rgb(key)), style.size_of(key), 1.0
            size_label = "Dimensione"
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.color = ColorButton(color, "Colore")
        self.size = QDoubleSpinBox()
        self.size.setRange(lo, 20.0)
        self.size.setSingleStep(0.5)
        self.size.setDecimals(1)
        self.size.setValue(size)
        self.size.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        form.addRow("Colore", self.color)
        form.addRow(size_label, self.size)
        lay.addLayout(form)
        row = QHBoxLayout()
        hide = QPushButton("Nascondi")
        reset = QPushButton("Ripristina")
        reset.setToolTip("Toglie tutti i ritocchi di questo elemento")
        row.addWidget(hide)
        row.addWidget(reset)
        lay.addLayout(row)
        lay.addWidget(QLabel("Per rivederlo: Aspetto → «Ripristina i ritocchi»."))
        self.color.changed.connect(lambda c: ap.edit_element(kind, key, color=c))
        self.size.valueChanged.connect(lambda v: ap.edit_element(kind, key, size=float(v)))
        hide.clicked.connect(lambda _=False: (ap.edit_element(kind, key, hide=True), self.close()))
        reset.clicked.connect(lambda _=False: (ap.edit_element(kind, key, reset=True), self.close()))


def open_element_dialog(win, kind: str, key: str, pos: QPoint) -> None:
    old = getattr(win, "_element_dialog", None)
    if old is not None:
        old.close()
    dlg = ElementDialog(win.appearance, win.view.style, kind, key, win)
    dlg.move(pos + QPoint(12, 12))
    dlg.show()
    win._element_dialog = dlg
