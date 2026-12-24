"""Scheletri del Confronto: stile di ogni lato e menu per togliere o rimettere segmenti e punti."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, Signal
from PySide6.QtWidgets import QMenu, QWidget

from kinemetra.compare import Lift
from kinemetra.pose.skeleton import INDEX
from kinemetra.ui.duel_look import LookStore
from kinemetra.ui.duel_look_menu import click_menu, skeleton_menu
from kinemetra.ui.overlay_style import CUSTOM, OverlayStyle

NAMES = {i: n for n, i in INDEX.items()}


def angle_shown(style: OverlayStyle, lift: Lift, key: str) -> bool:
    """Come nel video normale: niente goniometro se e' tolto uno dei segmenti che lo formano."""
    if not style.angles_follow_parts or key not in lift.geom:
        return True
    kind, idx, _ = lift.geom[key]
    return not style.angle_hidden(kind, [NAMES[i] for i in idx])


class DuelSkeleton(QObject):
    changed = Signal(object)            # video di lavoro di cui sono cambiati i segmenti mostrati

    def __init__(self, default: Callable[[], OverlayStyle], say: Callable[[str], None], parent: QWidget) -> None:
        super().__init__(parent)
        self.looks, self.say = LookStore(default), say
        self.menu: QMenu | None = None

    def style(self, video: Path, color: str, side: str | None) -> OverlayStyle:
        """Parti, linee e punti come nel video normale; colore del lato del confronto (A o B)."""
        look = self.looks.style(video)
        return OverlayStyle(palette=CUSTOM, custom=(color, color, color), side=side, parts=look.parts,
                            hidden_bones=look.hidden_bones, hidden_points=look.hidden_points,
                            show_points=look.show_points, show_hip_center=look.show_hip_center,
                            angles_follow_parts=look.angles_follow_parts)

    def show_parts(self, videos: list[tuple[str, Path]], pos: QPoint) -> None:
        """`videos`: (lato, video) caricati; il menu vale per tutti."""
        if not videos:
            return
        paths = {v for _, v in videos}
        self.menu = skeleton_menu(self.looks, videos, lambda fn: self._apply(paths, fn), self.parent())
        self.menu.popup(pos)

    def show_hits(self, hits: list[tuple[str, Path, str, str]], pos: QPoint) -> None:
        """`hits`: (lato, video, tipo, chiave) sotto il clic."""
        if not hits:
            return
        videos = {h[1] for h in hits}
        self.menu = click_menu(self.looks, hits, lambda fn: self._apply(videos, fn), self.parent())
        self.menu.popup(pos)

    def _apply(self, videos: set[Path], action: Callable[[], None]) -> None:
        try:
            action()
        except OSError as exc:
            self.say(f"Scelta non salvata nel video: {exc}")
        for video in videos:
            self.changed.emit(video)
