"""Chip: filtro o scelta rapida che si accende e si spegne."""

from __future__ import annotations

from PySide6.QtWidgets import QPushButton

from kinemetra.ui.kit.button import set_variant


class Chip(QPushButton):
    def __init__(self, text: str = "", *, checked: bool = False, parent=None) -> None:
        super().__init__(text, parent)
        set_variant(self, "chip")
        self.setCheckable(True)
        self.setChecked(checked)
