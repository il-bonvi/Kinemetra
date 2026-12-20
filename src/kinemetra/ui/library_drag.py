"""Trascinare schede sull'atleta in colonna: formato dei dati, lista che riceve, avvio del trascinamento."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QMimeData, Qt, Signal
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import QApplication, QListWidget

MIME = "application/x-kinemetra-lifts"
NAME_ROLE = Qt.ItemDataRole.UserRole


def pack(folders: list[Path | str]) -> QMimeData:
    m = QMimeData()
    m.setData(MIME, "\n".join(str(f) for f in folders).encode())
    return m


def unpack(m: QMimeData) -> list[str]:
    return bytes(m.data(MIME)).decode().split("\n") if m.hasFormat(MIME) else []


def start_drag(source, folders: list[Path | str], preview=None) -> None:
    drag = QDrag(source)
    drag.setMimeData(pack(folders))
    if preview is not None:
        drag.setPixmap(preview)
    drag.exec(Qt.DropAction.MoveAction)


def moved_enough(a, b) -> bool:
    return (a - b).manhattanLength() >= QApplication.startDragDistance()


class AthleteDropList(QListWidget):
    """Lista degli atleti: accetta schede trascinate sopra una riga con un nome (non «Tutti»)."""

    lifts_dropped = Signal(list, str)          # cartelle delle alzate, nome dell'atleta

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(False)
        self._over = None

    def _target(self, pos):
        it = self.itemAt(pos)
        return it if it is not None and it.data(NAME_ROLE) else None

    def _mark(self, it) -> None:
        if it is not self._over:
            self._over = it
            self.viewport().update()

    def dragEnterEvent(self, ev) -> None:
        if ev.mimeData().hasFormat(MIME):
            ev.acceptProposedAction()
        else:
            ev.ignore()

    def dragMoveEvent(self, ev) -> None:
        it = self._target(ev.position().toPoint()) if ev.mimeData().hasFormat(MIME) else None
        self._mark(it)
        ev.acceptProposedAction() if it is not None else ev.ignore()

    def dragLeaveEvent(self, ev) -> None:
        self._mark(None)
        super().dragLeaveEvent(ev)

    def dropEvent(self, ev) -> None:
        it = self._target(ev.position().toPoint())
        self._mark(None)
        folders = unpack(ev.mimeData())
        if it is None or not folders:
            ev.ignore()
            return
        ev.acceptProposedAction()
        self.lifts_dropped.emit(folders, it.data(NAME_ROLE))

    def paintEvent(self, ev) -> None:
        super().paintEvent(ev)
        if self._over is not None:
            from PySide6.QtGui import QColor, QPainter, QPen
            from kinemetra.ui import theme
            p = QPainter(self.viewport())
            p.setPen(QPen(QColor(theme.tokens().accento), 2))
            p.drawRect(self.visualItemRect(self._over).adjusted(1, 1, -1, -1))
