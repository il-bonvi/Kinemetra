"""Geometria dello zoom del video (senza Qt): ingrandimento e punto del video al centro del riquadro.

Un punto del video `v` si vede, nel riquadro che parte da `x0` ed è largo `pw`, a
`x0 + pw/2 + (v - cx) * s`, con `s = base * zoom` (pixel dello schermo per pixel del video) e
`base` la scala che fa entrare tutto il video. Con zoom 1 il video sta intero e centrato.
"""

from __future__ import annotations

MIN_ZOOM, MAX_ZOOM = 1.0, 16.0


class ZoomState:
    def __init__(self) -> None:
        self.zoom = 1.0
        self.cx = self.cy = 0.0       # punto del video al centro del riquadro (pixel del video)

    def reset(self, w: float, h: float) -> None:
        self.zoom, self.cx, self.cy = 1.0, w / 2, h / 2

    def zoom_at(self, factor: float, offset: tuple[float, float], base: float,
                size: tuple[float, float], pane: tuple[float, float]) -> bool:
        """Cambia lo zoom tenendo fermo il punto sotto il cursore.

        `offset` = posizione del cursore rispetto al centro del riquadro (pixel dello schermo),
        `size` = (larghezza, altezza) del video, `pane` = dimensione del riquadro.
        Restituisce False se lo zoom non è cambiato (già al limite)."""
        new = min(MAX_ZOOM, max(MIN_ZOOM, self.zoom * factor))
        if new == self.zoom:
            return False
        s_old, ox, oy = base * self.zoom, *offset
        px, py = self.cx + ox / s_old, self.cy + oy / s_old       # punto del video sotto il cursore
        self.zoom = new
        s = base * new
        self.cx, self.cy = px - ox / s, py - oy / s
        self.clamp(base, size, pane)
        return True

    def pan(self, dx: float, dy: float, base: float, size: tuple[float, float],
            pane: tuple[float, float]) -> None:
        """Sposta il video di (dx, dy) pixel dello schermo (il contenuto segue il cursore)."""
        s = base * self.zoom
        self.cx -= dx / s
        self.cy -= dy / s
        self.clamp(base, size, pane)

    def clamp(self, base: float, size: tuple[float, float], pane: tuple[float, float]) -> None:
        """Il bordo del video non entra nel riquadro: niente sfondo vuoto oltre il video."""
        s = base * self.zoom
        self.cx = _limit(self.cx, size[0], pane[0] / s)
        self.cy = _limit(self.cy, size[1], pane[1] / s)

    def region(self, base: float, size: tuple[float, float],
               pane: tuple[float, float]) -> tuple[float, float, float, float]:
        """Parte del video visibile nel riquadro (x0, y0, x1, y1), in pixel del video."""
        s = base * self.zoom
        hx, hy = pane[0] / s / 2, pane[1] / s / 2
        return (max(0.0, self.cx - hx), max(0.0, self.cy - hy),
                min(size[0], self.cx + hx), min(size[1], self.cy + hy))


def _limit(c: float, size: float, extent: float) -> float:
    """Centro ammesso su un asse: video più piccolo del riquadro → al centro; altrimenti dentro."""
    if extent >= size:
        return size / 2
    return min(max(c, extent / 2), size - extent / 2)
