"""Menu del Confronto per togliere e rimettere parti, linee e punti."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import QMenu, QWidget

from kinemetra.ui.appearance_colors import bone_label
from kinemetra.ui.duel_look import LookStore
from kinemetra.ui.element_popup import point_label
from kinemetra.ui.overlay_style import PARTS


def element_name(kind: str, key: str) -> str:
    return "linea " + bone_label(*key.split("|")) if kind == "bone" else "punto " + point_label(key)


def skeleton_menu(store: LookStore, videos: list[tuple[str, Path]], apply: Callable,
                  parent: QWidget | None = None) -> QMenu:
    """Un menu solo per tutti i video mostrati: parti spuntabili (valgono per tutti) e, sotto, gli
    elementi nascosti da rimettere. `videos`: (lato, video); `apply(fn)` esegue e ridisegna."""
    tags: dict[Path, str] = {}
    for tag, video in videos:
        tags.setdefault(video, tag)                 # stesso video in A e B: conta una volta
    styles = {v: store.style(v) for v in tags}
    menu = QMenu(parent)

    def every(fn: Callable[[Path], None]) -> None:
        apply(lambda: [fn(v) for v in tags])

    for key, name in PARTS:
        on = [tags[v] for v, st in styles.items() if key in st.parts]
        a = menu.addAction(name if len(on) in (0, len(tags)) else f"{name}  (solo in {', '.join(on)})")
        a.setCheckable(True)
        a.setChecked(len(on) == len(tags))
        a.toggled.connect(lambda checked, k=key: every(lambda v: store.set_part(v, k, checked)))
    menu.addSeparator()
    hidden = 0
    for video, st in styles.items():
        prefix = f"{tags[video]} · " if len(tags) > 1 else ""
        for kind, key in [("bone", k) for k in st.hidden_bones] + [("point", k) for k in st.hidden_points]:
            hidden += 1
            a = menu.addAction(f"{prefix}Rimostra {element_name(kind, key)}")
            a.triggered.connect(lambda _=False, v=video, k=kind, c=key: apply(lambda: store.show(v, k, c)))
    a = menu.addAction("Rimostra tutto")
    a.setEnabled(bool(hidden) or any(st.parts != type(st)().parts for st in styles.values()))
    a.triggered.connect(lambda _=False: every(store.show_all))
    menu.addSeparator()
    menu.addAction("Per togliere una linea o un punto: cliccaci sopra").setEnabled(False)
    return menu


def click_menu(store: LookStore, hits: list[tuple[str, Path, str, str]], apply: Callable,
               parent: QWidget | None = None) -> QMenu:
    """`hits`: (lato, video, tipo, chiave) sotto il clic; con due scheletri coincidenti sono due voci."""
    menu = QMenu(parent)
    tags = len({h[0] for h in hits}) > 1
    seen = set()
    for tag, video, kind, key in hits:
        if (video, kind, key) in seen:          # stesso video in A e B: una voce sola
            continue
        seen.add((video, kind, key))
        a = menu.addAction((f"{tag} · " if tags else "") + "Nascondi " + element_name(kind, key))
        a.triggered.connect(lambda _=False, v=video, k=kind, c=key: apply(lambda: store.hide(v, k, c)))
    return menu
