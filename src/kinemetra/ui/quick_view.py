"""Interruttori rapidi sul video: mostrano o nascondono al volo gli elementi principali.

Valgono solo per il video aperto, in questa visione: Aspetto, i file salvati e l'export non cambiano.
Toccare un elemento in Aspetto (o con la sua scorciatoia) riporta quell'interruttore a seguirlo.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QMenu, QToolButton, QWidget

from kinemetra.ui.kit.chip import Chip
from kinemetra.ui.overlay_style import OverlayStyle

ITEMS = (("path", "Traiettoria", "Traiettoria del bilanciere"), ("disc", "Bilanciere", "Disco sul video"),
         ("skeleton", "Scheletro", "Scheletro sull'atleta"), ("trail", "Scie", "Scie delle articolazioni"),
         ("turns", "Inversioni",
          "Dove l'articolazione smette di salire o di scendere: clic sul punto per andarci"))


class QuickView(QFrame):
    changed = Signal()                       # c'e' da ridisegnare il video

    def __init__(self, parent: QWidget, saved: Callable[[], dict[str, bool]],
                 available: Callable[[], dict[str, bool]]) -> None:
        """`saved`: cosa mostra Aspetto; `available`: per quali elementi ci sono i dati."""
        super().__init__(parent)
        self.setObjectName("ContextBar")
        self.saved, self.available = saved, available
        self._over: dict[str, bool] = {}
        self._last: dict[str, bool] = {}
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 4)
        lay.setSpacing(4)
        self.chips: dict[str, Chip] = {}
        for key, text, tip in ITEMS:
            chip = Chip(text)
            chip.setToolTip(f"{tip}: acceso/spento solo qui, senza cambiare Aspetto")
            chip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            chip.clicked.connect(lambda on, k=key: self._set(k, on))
            lay.addWidget(chip)
            self.chips[key] = chip
        self.hide()

    def add_joints(self, names: dict[str, str], chosen: set[str]) -> None:
        """Il menu accanto a «Inversioni»: di quali articolazioni (`chosen` si aggiorna qui)."""
        self.joints_button = QToolButton()
        self.joints_button.setText("▾")
        self.joints_button.setToolTip("Di quali articolazioni mostrare le inversioni")
        self.joints_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.joints_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.joints_button.setStyleSheet("QToolButton::menu-indicator { image: none; }")
        menu = QMenu(self.joints_button)
        self.joint_actions = {}
        for key, text in names.items():
            action = menu.addAction(text)
            action.setCheckable(True)
            action.setChecked(key in chosen)
            action.toggled.connect(lambda on, k=key: self._joint(chosen, k, on))
            self.joint_actions[key] = action
        self.joints_button.setMenu(menu)
        self.layout().addWidget(self.joints_button)

    def _joint(self, chosen: set[str], key: str, on: bool) -> None:
        chosen.add(key) if on else chosen.discard(key)
        if on and self.chips["turns"].isEnabled():
            self._over["turns"] = True             # sceglierne una accende le inversioni
            self.chips["turns"].setChecked(True)
        self.changed.emit()

    def show_item(self, key: str, saved: bool) -> bool:
        return self._over.get(key, saved)

    def apply(self, style: OverlayStyle) -> OverlayStyle:
        """Lo stile da usare sul video: quello scelto, con gli interruttori sopra."""
        changes: dict = {}
        for key, field in (("path", "bar_path"), ("trail", "trail")):
            if key in self._over:
                mode = getattr(style, field)
                changes[field] = (mode if mode != "off" else "grow") if self._over[key] else "off"
        if "disc" in self._over:
            changes["bar_disc"] = self._over["disc"]
        return replace(style, **changes) if changes else style

    def reset(self) -> None:
        """Video nuovo: si riparte da Aspetto."""
        self._over, self._last = {}, {}
        self.sync()
        self.changed.emit()

    def sync(self) -> None:
        saved, available = self.saved(), self.available()
        dropped = [k for k in self._over if k in self._last and saved[k] != self._last[k]]
        for k in dropped:                      # cambiato in Aspetto: vince la scelta fatta li'
            del self._over[k]
        self._last = saved
        for key, chip in self.chips.items():
            chip.setEnabled(available[key])
            chip.setChecked(available[key] and self.show_item(key, saved[key]))
        if hasattr(self, "joints_button"):
            self.joints_button.setEnabled(available["turns"])
        if dropped:
            self.changed.emit()

    def _set(self, key: str, on: bool) -> None:
        self._over[key] = on
        self.changed.emit()

    def place(self) -> None:
        self.adjustSize()
        self.move(max(0, self.parentWidget().width() - self.width() - 12), 12)
        self.raise_()
