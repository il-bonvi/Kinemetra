"""Sopra il video: HUD con i dati del frame (tasto H) e barra flottante della correzione."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget

from kinemetra.ui.kit import Button


class Hud(QLabel):
    """Etichetta in alto a sinistra, trasparente al mouse."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("Hud")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.move(12, 12)
        self.hide()
        self.shown_by_user = True

    def set_info(self, text: str) -> None:
        self.setText(text)
        self.adjustSize()

    def set_enabled_hud(self, on: bool) -> None:
        self.shown_by_user = on
        self.setVisible(on and bool(self.text()))


class ContextBar(QFrame):
    """Azioni di correzione sul frame, in basso al centro del video."""

    action = Signal(str)

    ITEMS = (("confirm", "Conferma [C]"), ("restore", "Ripristina [R]"), ("interp", "Interpola [P]"),
             ("undo", "Annulla [Ctrl+Z]"), ("redo", "Ripeti [Ctrl+Y]"))

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("ContextBar")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(6)
        for key, text in self.ITEMS:
            b = Button(text, "primary" if key == "confirm" else "secondary")
            b.clicked.connect(lambda _c=False, k=key: self.action.emit(k))
            lay.addWidget(b)
        self.hide()

    def place(self) -> None:
        p = self.parentWidget()
        self.adjustSize()
        self.move(max(0, (p.width() - self.width()) // 2), max(0, p.height() - self.height() - 16))
        self.raise_()
