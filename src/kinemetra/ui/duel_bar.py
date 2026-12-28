"""Traiettoria del bilanciere nel Confronto: dischi disegnati di ogni video, scelta e posizione nel frame.

La scelta (nessuna / si disegna / fissa, disco) parte sempre spenta. Linea, spessore e colori seguono
i valori di base finché non si cambiano qui, e la scelta viene ricordata. Di base linea e spessore sono
quelli di Aspetto; il colore, sovrapposti, è quello dello scheletro del lato (A blu, B arancio) e,
affiancati, quello di Aspetto.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QPoint, QSettings, Signal
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu, QWidget

from kinemetra.barbell.annotations import load_annotations
from kinemetra.ui.bar_overlay import bar_shape
from kinemetra.ui.color_picker import ColorPicker
from kinemetra.ui.compare_plot import COLOR_A, COLOR_B
from kinemetra.ui.overlay_style import BAR_LINES, BAR_PATHS, OverlayStyle


SIDE = "side"                                   # colore di quando i video sono affiancati
COLORS = [("A", "Colore di A nei sovrapposti…"), ("B", "Colore di B nei sovrapposti…"),
          (SIDE, "Colore quando affiancati…")]
BASE = {"A": COLOR_A, "B": COLOR_B}
WIDTHS = [1.0, 2.0, 3.0, 4.0, 6.0, 8.0]


def bar_track(working: Path, fps: float, n_frames: int, reps):
    """Traiettoria di tutte le rep dai dischi disegnati nel video, o None."""
    try:
        ann = load_annotations(working)
    except ValueError:
        return None
    spans = [(r.start, r.end) for r in reps]
    return ann.trajectory(n_frames, fps, spans) if spans else None


class DuelBar(QObject):
    changed = Signal()

    def __init__(self, look: Callable[[], OverlayStyle], say: Callable[[str], None], parent: QWidget) -> None:
        super().__init__(parent)
        self.look, self.say = look, say
        self.anchor = parent              # dove si apre la scelta del colore
        self.path, self.disc = "off", False
        self.menu = QMenu(parent)
        group = QActionGroup(self.menu)
        self.actions: dict[str, QAction] = {}
        for text, key in BAR_PATHS:
            a = self.menu.addAction(text)
            a.setCheckable(True)
            a.setChecked(key == self.path)
            group.addAction(a)
            a.triggered.connect(lambda _c=False, k=key: self.choose(path=k))
            self.actions[key] = a
        self.menu.addSeparator()
        self.disc_action = self.menu.addAction("Mostra anche il disco")
        self.disc_action.setCheckable(True)
        self.disc_action.toggled.connect(lambda on: self.choose(disc=on))
        self.menu.addSeparator()
        self.choices = {"stroke": self._submenu("Linea", "stroke", BAR_LINES),
                        "width": self._submenu("Spessore", "width", [(f"{w:g}", w) for w in WIDTHS])}
        for key, text in COLORS:
            self.menu.addAction(text, lambda k=key: self._pick(k))
        self.menu.addAction("Stile di base", self.reset_style)
        self._picker: ColorPicker | None = None

    def popup(self, pos: QPoint) -> None:
        self.menu.popup(pos)

    def choose(self, path: str | None = None, disc: bool | None = None) -> None:
        self.path = self.path if path is None else path
        self.disc = self.disc if disc is None else disc
        self.changed.emit()

    def _submenu(self, title: str, name: str, options) -> dict:
        """Voci a scelta singola; la prima (None) è «come in Aspetto»."""
        menu = self.menu.addMenu(title)
        group = QActionGroup(menu)
        saved = self.saved(name)
        out = {}
        for text, value in [("Come in Aspetto", None), *options]:
            a = menu.addAction(text)
            a.setCheckable(True)
            a.setChecked(str(saved) == str(value))
            group.addAction(a)
            a.triggered.connect(lambda _c=False, v=value: self.set_value(name, v))
            out[value] = a
        return out

    def saved(self, name: str):
        """Valore scelto nel Confronto, o None se segue quello di base."""
        return QSettings("Kinemetra", "Kinemetra").value(f"duel/bar_{name}")

    def set_value(self, name: str, value) -> None:
        cfg = QSettings("Kinemetra", "Kinemetra")
        cfg.remove(f"duel/bar_{name}") if value is None else cfg.setValue(f"duel/bar_{name}", value)
        if name in self.choices:
            self.choices[name][value].setChecked(True)
        self.changed.emit()

    def reset_style(self) -> None:
        for name in (*self.choices, *(f"color_{k}" for k, _ in COLORS)):
            self.set_value(name, None)

    def color(self, key: str, default: str | None = None) -> str:
        """Colore di un lato ("A", "B"…) sovrapposti, o di quando sono affiancati (`SIDE`).
        `default`: il colore del lato, per quelli senza una voce nel menu."""
        return str(self.saved(f"color_{key}") or BASE.get(key) or default or self.look().bar_color)

    def _pick(self, key: str) -> None:
        self._picker = ColorPicker(self.color(key), self.parent())
        self._picker.picked.connect(lambda c, k=key: self.set_value(f"color_{k}", c))
        self._picker.open_near(self.anchor)

    @property
    def on(self) -> bool:
        return self.path != "off" or self.disc

    def check(self, slots) -> None:
        """Acceso senza nulla da mostrare: dirlo."""
        loaded = [s for s in slots if s.path is not None]
        if self.on and loaded and all(s.track is None for s in loaded):
            self.say("Nessun disco disegnato in questi video (scheda Bilanciere ▸ Disegna).")

    def style(self, base: OverlayStyle, slot, overlaid: bool) -> OverlayStyle:
        """Lo stile dello scheletro di un lato, più la traiettoria scelta."""
        look = self.look()
        return replace(base, bar_path=self.path, bar_disc=self.disc, bar_color=self.color(slot.tag, slot.color) if overlaid else self.color(SIDE),
                       bar_width=float(self.saved("width") or look.bar_width),
                       bar_stroke=str(self.saved("stroke") or look.bar_stroke),
                       bar_opacity=look.bar_opacity, bar_dot=look.bar_dot)

    def shape(self, slot, frame: float, style: OverlayStyle):
        """(percorso, disco, diametro, punta) del lato al frame (anche frazionario), o None."""
        t = slot.track
        if t is None:
            return None
        i = int(round(frame))
        k = slot.reps.at(i)
        span = None if k is None else (slot.reps[k].start, slot.reps[k].end)
        return bar_shape(t.xy, t.ring, i, span, style)


def place(shape, origin: np.ndarray, mirror: bool, scale: float):
    """La traiettoria nelle coordinate dei sovrapposti (come `superpose.pose_at` per lo scheletro)."""
    if shape is None:
        return None
    path, current, ring, dot = shape

    def move(points):
        if points is None:
            return None
        xy = (np.asarray(points, dtype=float) - origin) * scale
        if mirror:
            xy[..., 0] *= -1
        return xy

    a, b, angle = ring
    return move(path), move(current), (a * scale, b * scale, (180.0 - angle) % 180.0 if mirror else angle), move(dot)
