"""Sezione comprimibile: titolo cliccabile con freccia e un corpo che si apre e si chiude."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFormLayout, QSizePolicy, QToolButton, QVBoxLayout, QWidget

_HEAD_STYLE = ("QToolButton { border: none; border-bottom: 1px solid palette(mid); font-weight: 600;"
               " padding: 6px 2px; text-align: left; }")


class Section(QWidget):
    """Titolo + corpo. `form` è un modulo etichetta/controllo; `add` aggiunge altri widget sotto."""

    def __init__(self, title: str, *, opened: bool = True, parent=None) -> None:
        super().__init__(parent)
        self.head = QToolButton()
        self.head.setText(title)
        self.head.setCheckable(True)
        self.head.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.head.setStyleSheet(_HEAD_STYLE)
        self.head.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.head.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.body = QWidget()
        self._body_layout = QVBoxLayout(self.body)
        self._body_layout.setContentsMargins(4, 6, 0, 8)
        self.form = QFormLayout()
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self._body_layout.addLayout(self.form)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.head)
        lay.addWidget(self.body)
        self.head.toggled.connect(self._show)
        self.head.setChecked(opened)
        self._show(opened)

    def add(self, widget: QWidget) -> None:
        self._body_layout.addWidget(widget)

    def is_open(self) -> bool:
        return self.head.isChecked()

    def _show(self, opened: bool) -> None:
        self.head.setArrowType(Qt.ArrowType.DownArrow if opened else Qt.ArrowType.RightArrow)
        self.body.setVisible(opened)
