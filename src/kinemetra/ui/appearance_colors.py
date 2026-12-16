"""Colori scelti uno per uno: singole linee dello scheletro e singoli angoli."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QGridLayout, QGroupBox, QLabel, QPushButton, QVBoxLayout,
                               QWidget)

from kinemetra.pose.skeleton import BONES
from kinemetra.ui.color_button import ColorButton

_IT = {"shoulder": "spalla", "elbow": "gomito", "wrist": "polso", "hip": "anca", "knee": "ginocchio",
       "ankle": "caviglia", "heel": "tallone", "toe": "punta", "nose": "naso", "neck": "collo"}


def bone_key(a: str, b: str) -> str:
    return f"{a}|{b}"


def bone_label(a: str, b: str) -> str:
    """Es. ("l_knee", "l_ankle") -> "ginocchio–caviglia sx"."""
    side = {"l_": " sx", "r_": " dx"}.get(a[:2], "") if a[:2] == b[:2] else ""
    name = lambda n: _IT[n[2:] if n[:2] in ("l_", "r_") else n]  # noqa: E731
    return f"{name(a)}–{name(b)}{side}"


class _Fold(QGroupBox):
    """Gruppo che si apre e si chiude (chiuso di default: sono tante righe)."""

    def __init__(self, title: str) -> None:
        super().__init__(title)
        self.setCheckable(True)
        self.setChecked(False)
        self.body = QWidget()
        self.grid = QGridLayout(self.body)
        self.grid.setContentsMargins(0, 0, 0, 0)
        lay = QVBoxLayout(self)
        lay.addWidget(self.body)
        self.body.setVisible(False)
        self.toggled.connect(self.body.setVisible)


class ColorLists(QWidget):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.bone_over: dict[str, str] = {}
        self.angle_over: dict[str, str] = {}
        self.angle_hidden: set[str] = set()      # angoli di cui non si mostra il valore sul video
        self._line_default = lambda name: "#ffffff"  # noqa: E731
        self._angle_default: dict[str, str] = {}
        self._bones: dict[str, ColorButton] = {}
        self._angles: dict[str, ColorButton] = {}
        self._shows: dict[str, QCheckBox] = {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.bone_fold = _Fold("Linee una per una")
        for n, (a, b) in enumerate(BONES):
            btn = ColorButton("#ffffff", bone_label(a, b))
            btn.changed.connect(lambda c, k=bone_key(a, b): self._set(self.bone_over, k, c))
            self._bones[bone_key(a, b)] = btn
            self.bone_fold.grid.addWidget(QLabel(bone_label(a, b)), n, 0)
            self.bone_fold.grid.addWidget(btn, n, 1)
        reset = QPushButton("Ripristina i colori delle linee")
        reset.clicked.connect(lambda _=False: self._reset(self.bone_over))
        self.bone_fold.grid.addWidget(reset, len(BONES), 0, 1, 2)
        self.angle_fold = _Fold("Singoli angoli (valore e colore)")
        self.angle_hint = QLabel("Analizza il video per vedere gli angoli.")
        self.angle_fold.grid.addWidget(self.angle_hint, 0, 0, 1, 3)
        lay.addWidget(self.bone_fold)
        lay.addWidget(self.angle_fold)

    def _set(self, over: dict, key: str, color: str) -> None:
        over[key] = color
        self.changed.emit()

    def _reset(self, over: dict) -> None:
        over.clear()
        self.refresh()
        self.changed.emit()

    def _toggle_angle(self, key: str, on: bool) -> None:
        (self.angle_hidden.discard if on else self.angle_hidden.add)(key)
        self.changed.emit()

    def _show_all(self) -> None:
        self.angle_hidden.clear()
        self.refresh()
        self.changed.emit()

    def set_overrides(self, bones, angles, hidden=()) -> None:
        self.bone_over, self.angle_over = dict(bones), dict(angles)
        self.angle_hidden = set(hidden)
        self.refresh()

    def set_line_default(self, fn) -> None:
        """`fn(nome_punto) -> "#rrggbb"`: colore delle linee senza scelta (segue la palette)."""
        self._line_default = fn
        self.refresh()

    def set_angles(self, defaults: dict[str, str]) -> None:
        """Angoli dell'analisi (id -> colore automatico); ricostruisce l'elenco."""
        self._angle_default = dict(defaults)
        for w in self._angles.values():
            w.setParent(None)
        for i in range(self.angle_fold.grid.count() - 1, 0, -1):
            it = self.angle_fold.grid.takeAt(i)
            if it.widget() is not None:
                it.widget().setParent(None)
        self._angles, self._shows = {}, {}
        self.angle_hint.setVisible(not defaults)
        for n, key in enumerate(defaults, start=1):
            btn = ColorButton(defaults[key], key)
            btn.changed.connect(lambda c, k=key: self._set(self.angle_over, k, c))
            self._angles[key] = btn
            self.angle_fold.grid.addWidget(QLabel(key), n, 0)
            self.angle_fold.grid.addWidget(btn, n, 1)
            show = QCheckBox("Valore")
            show.setToolTip("Mostra il valore e l'arco di questo angolo sul video (lo scheletro non cambia)")
            show.toggled.connect(lambda on, k=key: self._toggle_angle(k, on))
            self._shows[key] = show
            self.angle_fold.grid.addWidget(show, n, 2)
        if defaults:
            reset = QPushButton("Ripristina i colori degli angoli")
            reset.clicked.connect(lambda _=False: self._reset(self.angle_over))
            self.angle_fold.grid.addWidget(reset, len(defaults) + 1, 0, 1, 3)
            every = QPushButton("Mostra tutti i valori")
            every.clicked.connect(lambda _=False: self._show_all())
            self.angle_fold.grid.addWidget(every, len(defaults) + 2, 0, 1, 3)
        self.refresh()

    def refresh(self) -> None:
        for (a, b), key in ((ab, bone_key(*ab)) for ab in BONES):
            self._bones[key].set_color(self.bone_over.get(key) or self._line_default(a))
        for key, btn in self._angles.items():
            btn.set_color(self.angle_over.get(key) or self._angle_default.get(key, "#ffffff"))
        for key, show in self._shows.items():
            show.blockSignals(True)
            show.setChecked(key not in self.angle_hidden)
            show.blockSignals(False)
