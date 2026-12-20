"""Sezione comprimibile con apertura animata (sostituisce `ui/collapsible.py`)."""

from __future__ import annotations

from PySide6.QtCore import Property, Qt
from PySide6.QtWidgets import QFormLayout, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from kinemetra.ui.theme import motion

_FREE = 16777215     # QWIDGETSIZE_MAX


class Section(QWidget):
    """Titolo + corpo. `form` è un modulo etichetta/controllo; `add` aggiunge altri widget sotto."""

    def __init__(self, title: str, *, opened: bool = True, parent=None) -> None:
        super().__init__(parent)
        self.head = QToolButton()
        self.head.setObjectName("SectionHead")
        self.head.setText(title)
        self.head.setCheckable(True)
        self.head.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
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
        self._anim = None
        self.head.toggled.connect(self._toggled)
        self.head.setChecked(opened)
        self._set_state(opened)

    @property
    def body_layout(self) -> QVBoxLayout:
        return self._body_layout

    def add(self, widget: QWidget) -> None:
        self._body_layout.addWidget(widget)

    def is_open(self) -> bool:
        return self.head.isChecked()

    def _toggled(self, opened: bool) -> None:
        self.head.setArrowType(Qt.ArrowType.DownArrow if opened else Qt.ArrowType.RightArrow)
        if self._anim is not None:           # un'animazione a metà: riparte da dov'è
            self._anim.stop()
            self._anim = None
        if not self.isVisible():
            self._set_state(opened)
            return
        start = self.body.height() if self.body.isVisible() else 0
        if opened:
            self.body.setMaximumHeight(start)
            self.body.setVisible(True)
            end = self._body_layout.sizeHint().height()
            self._anim = motion.animate(self, b"reveal", start, end, finished=self._finish_open)
        else:
            self._anim = motion.animate(self, b"reveal", start, 0, finished=self._finish_close)

    def _set_state(self, opened: bool) -> None:
        self.head.setArrowType(Qt.ArrowType.DownArrow if opened else Qt.ArrowType.RightArrow)
        self.body.setMaximumHeight(_FREE)
        self.body.setVisible(opened)

    def _finish_open(self) -> None:
        self._anim = None
        if self.is_open():
            self.body.setMaximumHeight(_FREE)

    def _finish_close(self) -> None:
        self._anim = None
        if not self.is_open():
            self.body.setVisible(False)
            self.body.setMaximumHeight(_FREE)

    def _get_reveal(self) -> int:
        return self.body.maximumHeight()

    def _set_reveal(self, h: int) -> None:
        self.body.setMaximumHeight(int(h))

    reveal = Property(int, _get_reveal, _set_reveal)
