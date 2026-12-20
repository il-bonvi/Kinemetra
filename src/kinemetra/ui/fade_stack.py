"""Pila di viste con dissolvenza breve nel cambio (solo la chrome: dura 150 ms, poi l'effetto sparisce)."""

from __future__ import annotations

from PySide6.QtWidgets import QGraphicsOpacityEffect, QStackedWidget, QWidget

from kinemetra.ui.theme import motion


class FadeStack(QStackedWidget):
    def fade_to(self, widget: QWidget) -> None:
        if widget is self.currentWidget():
            return
        self.setCurrentWidget(widget)
        if motion.reduced():
            return
        eff = QGraphicsOpacityEffect(widget)
        eff.setOpacity(0.0)
        widget.setGraphicsEffect(eff)
        self._anim = motion.animate(eff, b"opacity", 0.0, 1.0, finished=lambda: widget.setGraphicsEffect(None))
