"""Cursore del tempo senza ridisegnare le curve: il grafico sta in un'immagine, sopra c'è solo la riga.

Ridisegnare tutte le curve a ogni frame costava decine di millisecondi e rallentava la riproduzione.
"""

from __future__ import annotations

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap


class CursorCache:
    """Da mettere prima della classe pyqtgraph: `class X(CursorCache, pg.PlotWidget)`."""

    _cursor_x: float | None = None
    _cursor_boxes: tuple = ()
    _cache: QPixmap | None = None
    renders = 0                                    # quante volte si sono ridisegnate le curve

    def init_cursor(self, *viewboxes) -> None:
        """Da chiamare a grafico costruito, con i riquadri su cui va la riga."""
        self._cursor_boxes = viewboxes
        self.scene().changed.connect(self._scene_changed)

    def set_cursor(self, x: float) -> None:
        if x != self._cursor_x:
            self._cursor_x = x
            self.viewport().update()

    def _scene_changed(self, _rects) -> None:
        self._cache = None
        self.viewport().update()

    def cursor_lines(self) -> list[QLineF]:
        """Dove cade la riga, in pixel del widget (solo dentro i riquadri)."""
        if self._cursor_x is None:
            return []
        lines = []
        for box in self._cursor_boxes:
            (x0, x1), _y = box.viewRange()
            if not x0 <= self._cursor_x <= x1:
                continue
            area = box.sceneBoundingRect()
            x = box.mapViewToScene(QPointF(self._cursor_x, 0)).x()
            lines.append(QLineF(QPointF(self.mapFromScene(QPointF(x, area.top()))),
                                QPointF(self.mapFromScene(QPointF(x, area.bottom())))))
        return lines

    def paintEvent(self, _event) -> None:
        view = self.viewport()
        dpr = view.devicePixelRatioF()
        size = view.size() * dpr
        if self._cache is None or self._cache.size() != size:
            pm = QPixmap(size)
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pm)
            painter.setRenderHints(self.renderHints())
            self.render(painter, QRectF(view.rect()), view.rect())
            painter.end()
            self._cache = pm
            self.renders += 1
        p = QPainter(view)
        p.drawPixmap(0, 0, self._cache)
        p.setPen(QPen(QColor("white"), 1.5))
        for line in self.cursor_lines():
            p.drawLine(line)
