"""Altezza di video e grafici del Confronto: sotto quanto serve, il resto ai video (parte di DuelRoom)."""

from __future__ import annotations

from PySide6.QtCore import QTimer


class DuelBalance:
    def _rebalance(self) -> None:
        """Sono cambiate le cose da mostrare sotto: si ricalcola, anche dopo un bordo spostato."""
        self._dragged = False
        QTimer.singleShot(0, self._balance)

    def _balance(self) -> None:
        """Sotto solo quanto serve a grafici e metriche, tutto il resto ai video."""
        total = sum(self._split.sizes())
        if total > 0 and not self.graphs.isHidden() and not self._dragged:
            low = min(self.graphs.wanted_height(), total // 2)      # con tanti angoli la tabella scorre
            self._split.setSizes([total - low, low])

    def showEvent(self, e) -> None:
        super().showEvent(e)
        QTimer.singleShot(0, self._balance)

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        QTimer.singleShot(0, self._balance)
