"""Palette dei comandi (Ctrl+P): cerca qualunque azione dell'app e la esegue, con il tasto rapido a fianco.

Non è un dialogo modale: è una finestrella sopra la finestra, si chiude con Esc o cliccando altrove."""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QApplication, QFrame, QLineEdit, QListWidget, QListWidgetItem, QStyle,
                               QStyledItemDelegate, QVBoxLayout)

MAX_ROWS = 40


def _clean(text: str) -> str:
    return text.replace("&", "").strip()


def collect(menubar) -> list[tuple[str, QAction]]:
    """Tutte le azioni dei menu come («Menu › Voce», azione), nell'ordine dei menu."""
    out: list[tuple[str, QAction]] = []

    def walk(actions, prefix: str) -> None:
        for a in actions:
            if a.isSeparator():
                continue
            if a.menu() is not None:
                walk(a.menu().actions(), f"{prefix}{_clean(a.text())} › ")
            elif _clean(a.text()):
                out.append((f"{prefix}{_clean(a.text())}" if prefix else _clean(a.text()), a))

    walk(menubar.actions(), "")
    return out


def search(entries: list[tuple[str, QAction]], text: str) -> list[tuple[str, QAction]]:
    words = text.casefold().split()
    return [e for e in entries if all(w in e[0].casefold() for w in words)]


class _Row(QStyledItemDelegate):
    """Nome a sinistra, tasto rapido a destra: niente widget dentro le righe, così il mouse funziona."""

    def paint(self, painter, option, index) -> None:
        style = option.widget.style()
        style.drawPrimitive(QStyle.PrimitiveElement.PE_PanelItemViewItem, option, painter, option.widget)
        r = option.rect.adjusted(8, 0, -8, 0)
        dim = option.palette.color(option.palette.ColorGroup.Disabled, option.palette.ColorRole.Text)
        sel = bool(option.state & QStyle.StateFlag.State_Selected)
        painter.save()
        painter.setPen(option.palette.highlightedText().color() if sel else option.palette.text().color())
        painter.drawText(r, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, index.data(Qt.ItemDataRole.DisplayRole))
        painter.setPen(dim)
        painter.drawText(r, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, index.data(Qt.ItemDataRole.UserRole + 1) or "")
        painter.restore()

    def sizeHint(self, option, index):
        sh = super().sizeHint(option, index)
        sh.setHeight(26)
        return sh


class CommandPalette(QFrame):
    def __init__(self, win) -> None:
        super().__init__(win)
        self.win = win
        self.setObjectName("Palette")
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("Cerca un comando…")
        self.edit.textChanged.connect(self._refill)
        self.edit.installEventFilter(self)
        self.list = QListWidget()
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.list.setItemDelegate(_Row(self.list))
        self.list.setMouseTracking(True)
        self.list.itemClicked.connect(lambda it: self._run(it))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)
        lay.addWidget(self.edit)
        lay.addWidget(self.list)
        self._entries: list[tuple[str, QAction]] = []
        self.hide()

    def open(self) -> None:
        self._entries = collect(self.win.menuBar())
        self.edit.clear()
        self._refill()
        w = min(580, max(320, self.win.width() - 40))
        self.setGeometry((self.win.width() - w) // 2, 56, w, 360)
        self.show()
        self.raise_()
        QApplication.instance().installEventFilter(self)   # Esc e clic fuori chiudono, qualunque cosa abbia il focus
        self.edit.setFocus()
        QTimer.singleShot(0, self.edit.setFocus)

    def hideEvent(self, ev) -> None:
        QApplication.instance().removeEventFilter(self)
        super().hideEvent(ev)

    def close_palette(self) -> None:
        self.hide()
        self.win.setFocus()

    def _refill(self) -> None:
        self.list.clear()
        for name, act in search(self._entries, self.edit.text())[:MAX_ROWS]:
            it = QListWidgetItem(name)
            it.setData(Qt.ItemDataRole.UserRole, act)
            it.setData(Qt.ItemDataRole.UserRole + 1, act.shortcut().toString())
            self.list.addItem(it)
            if not act.isEnabled():
                it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEnabled)
        if self.list.count():
            self.list.setCurrentRow(0)

    def eventFilter(self, obj, ev) -> bool:
        if self.isVisible():
            if ev.type() == QEvent.Type.KeyPress and ev.key() == Qt.Key.Key_Escape:
                self.close_palette()
                return True
            if ev.type() == QEvent.Type.MouseButtonPress:
                w = QApplication.widgetAt(ev.globalPosition().toPoint())
                if w is None or not (w is self or self.isAncestorOf(w)):
                    self.hide()
        if obj is self.edit:
            if ev.type() == QEvent.Type.KeyPress:
                k = ev.key()
                if k == Qt.Key.Key_Escape:
                    self.close_palette()
                    return True
                if k in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                    self.list.setCurrentRow(max(0, min(self.list.count() - 1, self.list.currentRow() + (1 if k == Qt.Key.Key_Down else -1))))
                    return True
                if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    if self.list.currentItem() is not None:
                        self._run(self.list.currentItem())
                    return True
        return super().eventFilter(obj, ev)

    def _run(self, item: QListWidgetItem) -> None:
        act = item.data(Qt.ItemDataRole.UserRole)
        self.close_palette()
        if act is not None and act.isEnabled():
            QTimer.singleShot(0, act.trigger)
