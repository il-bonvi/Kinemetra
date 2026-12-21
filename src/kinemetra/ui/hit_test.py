"""Quale punto o linea dello scheletro sta sotto il clic (coordinate del widget, senza Qt)."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator

import numpy as np

from kinemetra.pose.skeleton import BONES, INDEX
from kinemetra.ui.overlay_style import BONE_PART, POINT_PART, OverlayStyle


def _dist_segment(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    n = dx * dx + dy * dy
    t = 0.0 if n == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / n))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def _visible_points(xy: np.ndarray, bad: np.ndarray, to_widget: Callable[[float, float], tuple[float, float]],
                    st: OverlayStyle) -> Iterator[tuple[str, tuple[float, float]]]:
    """(nome, posizione sul widget) dei punti che si vedono davvero."""
    if not st.show_points:
        return
    for name, i in INDEX.items():
        part = POINT_PART[name]
        if (part not in st.parts or st.hides_side(name) or st.point_hidden(name)
                or (name == "hip_center" and not st.show_hip_center) or not np.isfinite(xy[i]).all()):
            continue
        if bad[i] and st.uncertain != "normal" and st.hides_uncertain(part):
            continue
        yield name, to_widget(*xy[i])


def points_inside(xy: np.ndarray, bad: np.ndarray, to_widget: Callable[[float, float], tuple[float, float]],
                  st: OverlayStyle, box: tuple[float, float, float, float]) -> list[str]:
    """Punti visibili dentro il riquadro (x0, y0, x1, y1), dati in qualsiasi ordine."""
    x0, x1 = sorted((box[0], box[2]))
    y0, y1 = sorted((box[1], box[3]))
    return [n for n, (x, y) in _visible_points(xy, bad, to_widget, st) if x0 <= x <= x1 and y0 <= y <= y1]


def hit(xy: np.ndarray, bad: np.ndarray, to_widget: Callable[[float, float], tuple[float, float]],
        st: OverlayStyle, pos: tuple[float, float], tol: float = 9.0) -> tuple[str, str] | None:
    """("point", nome) o ("bone", "a|b") dell'elemento disegnato piu' vicino a `pos`, o None.

    Conta solo cio' che si vede (parti, lato, nascosti, incerti nascosti). I punti vincono sulle
    linee quando il clic e' dentro al loro cerchio.
    """
    def xy_of(name: str):
        i = INDEX[name]
        return None if not np.isfinite(xy[i]).all() else (i, to_widget(*xy[i]))

    best_pt, d_pt = None, math.inf
    for name, q in _visible_points(xy, bad, to_widget, st):
        d = math.hypot(pos[0] - q[0], pos[1] - q[1])
        if d <= max(tol, st.size_of(name) + 4) and d < d_pt:
            best_pt, d_pt = name, d
    if best_pt is not None:
        return "point", best_pt
    best_b, d_b = None, math.inf
    for a, b in BONES:
        part = BONE_PART[(a, b)]
        if part not in st.parts or st.hides_side(a) or st.hides_side(b) or st.bone_hidden(a, b):
            continue
        pa, pb = xy_of(a), xy_of(b)
        if pa is None or pb is None:
            continue
        if (bad[pa[0]] or bad[pb[0]]) and st.uncertain != "normal" and st.hides_uncertain(part):
            continue
        d = _dist_segment(pos, pa[1], pb[1])
        if d <= max(tol * 0.8, st.width_of(a, b) / 2 + 4) and d < d_b:
            best_b, d_b = f"{a}|{b}", d
    return ("bone", best_b) if best_b is not None else None
