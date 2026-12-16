"""Stili rapidi e stili salvati: applica, salva i propri, elimina, torna a quello di prima."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QGridLayout, QGroupBox, QInputDialog, QMessageBox,
                               QPushButton)

from kinemetra.ui import look_store
from kinemetra.ui.overlay_style import QUICK_STYLES, OverlayStyle

_HINT = "Scegli uno stile…"


class LookBar(QGroupBox):
    """Cambia solo l'aspetto (lato, parti e intervalli restano). Prima di ogni cambio ricorda lo stato:
    «Torna indietro» ripristina lo stile personalizzato che avevi."""

    def __init__(self, get_style: Callable[[], OverlayStyle], set_style: Callable[[OverlayStyle], None],
                 parent=None) -> None:
        super().__init__("Stili", parent)
        self._get, self._set = get_style, set_style
        self._history: list[OverlayStyle] = []
        self.combo = QComboBox()
        self.combo.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.combo.activated.connect(self._chosen)
        self.save_btn = QPushButton("Salva questo stile…")
        self.save_btn.clicked.connect(lambda _=False: self.save_current())
        self.del_btn = QPushButton("Elimina uno stile…")
        self.del_btn.clicked.connect(lambda _=False: self.delete_one())
        self.back_btn = QPushButton("↩ Torna indietro")
        self.back_btn.clicked.connect(lambda _=False: self.undo())
        lay = QGridLayout(self)
        lay.addWidget(self.combo, 0, 0, 1, 2)
        lay.addWidget(self.back_btn, 1, 0, 1, 2)
        lay.addWidget(self.save_btn, 2, 0)
        lay.addWidget(self.del_btn, 2, 1)
        self.refresh()

    def refresh(self) -> None:
        self.combo.clear()
        self.combo.addItem(_HINT)
        self.combo.addItems(list(QUICK_STYLES))
        mine = look_store.list_looks()
        if mine:
            self.combo.insertSeparator(self.combo.count())
            self.combo.addItems([f"★ {n}" for n in mine])
        self.back_btn.setEnabled(bool(self._history))
        self.del_btn.setEnabled(bool(mine))

    def _remember(self) -> None:
        self._history.append(self._get())
        del self._history[:-20]
        self.back_btn.setEnabled(True)

    def _chosen(self, i: int) -> None:
        text = self.combo.itemText(i)
        if i > 0 and text:
            self.apply(text)
        self.combo.setCurrentIndex(0)

    def apply(self, name: str) -> None:
        """Applica uno stile rapido o salvato («★ nome»); lo stato attuale resta recuperabile."""
        cur = self._get()
        if name.startswith("★ "):
            new = cur.with_look_dict(look_store.load(name[2:]))
        else:
            new = cur.with_look(name)
        self._remember()
        self._set(new)

    def undo(self) -> None:
        if self._history:
            self._set(self._history.pop())
        self.back_btn.setEnabled(bool(self._history))

    def save_current(self, name: str | None = None) -> str | None:
        if name is None:
            name, ok = QInputDialog.getText(self, "Salva stile", "Nome dello stile (se esiste, viene sostituito):")
            if not ok:
                return None
        try:
            saved = look_store.save(name, self._get().look_dict())
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Stile non salvato", str(exc))
            return None
        self.refresh()
        return saved

    def delete_one(self, name: str | None = None) -> None:
        if name is None:
            names = look_store.list_looks()
            name, ok = QInputDialog.getItem(self, "Elimina stile", "Quale stile?", names, 0, False)
            if not ok:
                return
        look_store.delete(name)
        self.refresh()
