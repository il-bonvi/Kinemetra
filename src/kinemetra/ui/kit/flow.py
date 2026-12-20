"""Layout a righe che vanno a capo (per la griglia delle schede)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout, QWidgetItem


class FlowLayout(QLayout):
    def __init__(self, parent=None, gap: int = 10, equal: bool = False) -> None:
        super().__init__(parent)
        self._items: list[QWidgetItem] = []
        self._gap = gap
        self._equal = equal
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, i: int):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i: int):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._place(QRect(0, 0, width, 0), apply=False)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._place(rect, apply=True)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for it in self._items:
            size = size.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _place(self, rect: QRect, apply: bool) -> int:
        m = self.contentsMargins()
        area = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        rows: list[list] = [[]]
        x = area.x()
        for it in self._items:
            w = it.sizeHint().width()
            if rows[-1] and x + w > area.right() + 1:
                rows.append([])
                x = area.x()
            rows[-1].append(it)
            x += w + self._gap
        y = area.y()
        for r, row in enumerate(rows):
            h = max((it.sizeHint().height() for it in row), default=0)
            if apply:
                widths = [it.sizeHint().width() for it in row]
                if self._equal and row:               # la riga si riempie, con parti uguali
                    widths = [max(1, (area.width() - self._gap * (len(row) - 1)) // len(row))] * len(row)
                x = area.x()
                for it, w in zip(row, widths):
                    it.setGeometry(QRect(QPoint(x, y), QSize(w, h)))
                    x += w + self._gap
            y += h + (self._gap if r < len(rows) - 1 else 0)
        return y - rect.y() + m.bottom()
