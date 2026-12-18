"""Etichette degli angoli sul video e colori che ne derivano (per vista, esportazione e punti)."""

from __future__ import annotations

import numpy as np

from kinemetra.pose.skeleton import NAMES
from kinemetra.ui.angle_overlay import AngleLabel
from kinemetra.ui.overlay_style import OverlayStyle


def angle_colors(c, st: OverlayStyle) -> dict[str, str]:
    """Colore di ogni angolo: quello scelto nella scheda Aspetto, altrimenti quello automatico.
    `c` è l'AnalysisController."""
    base = c.graph.colors(list(c.result.values))
    base.update({k: col for k, col in st.angle_colors if k in base})
    return base


def vertex_colors(c, st: OverlayStyle) -> tuple:
    """Punto (vertice) -> colore dell'angolo spuntato che vi e' centrato."""
    colors, visible, out, mirror = angle_colors(c, st), c.panel.visible_keys(), {}, {}
    for key, (kind, idx, _ext) in c.result.anchors.items():
        if key in visible and kind in ("joint", "lines"):
            name = NAMES[idx[1] if kind == "joint" else idx[0]]
            out.setdefault(name, colors[key])
            if name[:2] in ("l_", "r_"):               # l'altro lato prende lo stesso colore
                mirror.setdefault(("r_" if name[0] == "l" else "l_") + name[2:], colors[key])
    for name, col in mirror.items():
        out.setdefault(name, col)
    return tuple(out.items())


def labels_at(c, i: int) -> list[AngleLabel]:
    """Angoli spuntati nella tabella al frame `i`, senza quelli che usano punti nascosti
    (per parte o per lato) se lo stile lo chiede."""
    r, a = c.result, c.analysis
    if r is None or a is None or i >= a.n_frames:
        return []
    st = c.style_at(i)
    colors, visible = angle_colors(c, st), c.panel.visible_keys()
    out = []
    for key, (kind, idx, ext) in r.anchors.items():
        v = r.values[key][i]
        xy = a.proc.points[i, list(idx), :2]
        if key not in visible or key in st.hidden_angles or not np.isfinite(v) or not np.isfinite(xy).all():
            continue
        names = [NAMES[j] for j in idx]
        if any(st.hides_side(n) for n in names):
            continue
        if st.angles_follow_parts and st.angle_hidden(kind, names):
            continue
        unsure = bool(r.unreliable[key][i]) and st.uncertain != "normal"
        if st.far_look != "auto" and any(st.is_far(NAMES[j]) for j in idx):
            unsure = False                           # lato lontano: vale la scelta, non l'incertezza
        out.append(AngleLabel(kind, tuple(map(tuple, xy.tolist())), f"{v:.0f}°", colors[key], unsure, ext,
                              float(v) if r.internal else None))
    return out
