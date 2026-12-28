"""Scie nel Confronto: il percorso di anca, spalla e ginocchio (lato vicino) lungo l'alzata.

Partono sempre spente; le articolazioni scelte vengono ricordate.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, QPoint, QSettings, Signal
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu, QWidget

from kinemetra.superpose import trail
from kinemetra.ui.overlay_style import TRAIL_JOINTS as JOINTS
from kinemetra.ui.overlay_style import TRAIL_MODES as MODES


class DuelTrails(QObject):
    changed = Signal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.mode = "off"
        saved = str(QSettings("Kinemetra", "Kinemetra").value("duel/trail_joints", "hip;shoulder;knee"))
        self.joints = {j for j in saved.split(";") if j}
        self.menu = QMenu(parent)
        group = QActionGroup(self.menu)
        self.actions: dict[str, QAction] = {}
        for text, key in MODES:
            a = self.menu.addAction(text)
            a.setCheckable(True)
            a.setChecked(key == self.mode)
            group.addAction(a)
            a.triggered.connect(lambda _c=False, k=key: self.choose(k))
            self.actions[key] = a
        self.menu.addSeparator()
        for text, key in JOINTS:
            a = self.menu.addAction(text)
            a.setCheckable(True)
            a.setChecked(key in self.joints)
            a.toggled.connect(lambda on, k=key: self.show_joint(k, on))
            self.actions[key] = a

    def popup(self, pos: QPoint) -> None:
        self.menu.popup(pos)

    def choose(self, mode: str) -> None:
        self.mode = mode
        self.actions[mode].setChecked(True)
        self.changed.emit()

    def show_joint(self, joint: str, on: bool) -> None:
        self.joints.add(joint) if on else self.joints.discard(joint)
        QSettings("Kinemetra", "Kinemetra").setValue("duel/trail_joints", ";".join(sorted(self.joints)))
        self.changed.emit()

    def paths(self, lift, frame: float, origin, mirror: bool, scale: float) -> list:
        """[(punti, non affidabili)] di un lato, rispetto a `origin` (0 = pixel del video)."""
        if self.mode == "off":
            return []
        return [trail(lift, joint, frame, origin, mirror, scale, self.mode == "full")
                for _, joint in JOINTS if joint in self.joints]
