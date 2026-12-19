"""Bottone con variante: primario (azione principale), secondario, fantasma, icona."""

from __future__ import annotations

from PySide6.QtWidgets import QPushButton

VARIANTS = ("primary", "secondary", "ghost", "icon", "chip")


def set_variant(button: QPushButton, variant: str) -> None:
    """Cambia la variante di un QPushButton qualunque e ridisegna lo stile."""
    if variant not in VARIANTS:
        raise ValueError(f"variante sconosciuta: {variant}")
    button.setProperty("variant", variant)
    button.style().unpolish(button)
    button.style().polish(button)


class Button(QPushButton):
    def __init__(self, text: str = "", variant: str = "secondary", *, tip: str = "", parent=None) -> None:
        super().__init__(text, parent)
        set_variant(self, variant)
        if tip:
            self.setToolTip(tip)

    @property
    def variant(self) -> str:
        return self.property("variant")

    @variant.setter
    def variant(self, value: str) -> None:
        set_variant(self, value)
