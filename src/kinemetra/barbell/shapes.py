"""Disco disegnato a mano: ellisse (o estremità del bilanciere scarico) in pixel del video."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

PLATE, END = "plate", "end"
MIN_AXIS_RATIO = 0.3   # oltre, non è più un disco visto "quasi di lato"


@dataclass(frozen=True)
class Disc:
    """Centro, semiasse lungo `a`, semiasse corto `b`, `angle` = direzione dell'asse lungo (gradi,
    in coordinate immagine: y verso il basso). `kind="end"` è un solo punto (a = b = 0)."""
    cx: float
    cy: float
    a: float = 0.0
    b: float = 0.0
    angle: float = 0.0
    kind: str = PLATE
    follow: bool = False       # il disco del bilanciere da seguire (al massimo uno per frame)
    auto: bool = False         # messo dall'inseguimento e non ancora controllato

    @property
    def diameter(self) -> float:
        """Asse lungo: resta vicino al diametro vero anche se il disco è visto di sbieco."""
        return 2 * self.a

    def box(self) -> tuple[float, float, float, float]:
        t = math.radians(self.angle)
        hw = math.hypot(self.a * math.cos(t), self.b * math.sin(t))
        hh = math.hypot(self.a * math.sin(t), self.b * math.cos(t))
        return self.cx - hw, self.cy - hh, self.cx + hw, self.cy + hh

    def rho(self, x: float, y: float) -> float:
        """Distanza "ellittica" dal centro: 1 sul bordo, meno dentro."""
        if self.a <= 0 or self.b <= 0:
            return math.inf
        t = math.radians(self.angle)
        dx, dy = x - self.cx, y - self.cy
        u = dx * math.cos(t) + dy * math.sin(t)
        v = -dx * math.sin(t) + dy * math.cos(t)
        return math.hypot(u / self.a, v / self.b)

    def moved_to(self, x: float, y: float) -> "Disc":
        return replace(self, cx=x, cy=y)

    def scaled(self, k: float) -> "Disc":
        return replace(self, a=self.a * k, b=self.b * k)

    def handle(self) -> tuple[float, float]:
        """Maniglia di schiacciamento: estremo dell'asse corto (in alto su un cerchio)."""
        t = math.radians(self.angle)
        return self.cx + self.b * math.sin(t), self.cy - self.b * math.cos(t)

    def squashed(self, x: float, y: float) -> "Disc":
        """Porta la maniglia verso (x, y): la distanza dà l'asse corto, la direzione la rotazione."""
        dx, dy = x - self.cx, y - self.cy
        d = math.hypot(dx, dy)
        if d <= 0:
            return self
        b = min(max(d, self.a * MIN_AXIS_RATIO), self.a)
        return replace(self, b=b, angle=(math.degrees(math.atan2(dy, dx)) + 90.0) % 180.0)


def circle(cx: float, cy: float, r: float, **kw) -> Disc:
    return Disc(cx, cy, r, r, **kw)


def ellipse_from_points(points) -> Disc:
    """Ellisse che passa (ai minimi quadrati) per almeno cinque punti del bordo."""
    pts = np.asarray(points, dtype=float)
    if len(pts) < 5:
        raise ValueError("Servono cinque punti sul bordo.")
    bad = ValueError("Con questi punti non viene un'ellisse: distribuiscili tutto attorno al bordo.")
    mean = pts.mean(axis=0)
    scale = float(np.abs(pts - mean).max())
    if scale <= 0:
        raise bad
    x, y = ((pts - mean) / scale).T                      # coordinate piccole: conti stabili
    design = np.column_stack([x * x, x * y, y * y, x, y, np.ones_like(x)])
    _u, s, vt = np.linalg.svd(design)
    if s[4] < 1e-6 * s[0]:                               # punti doppi o allineati: infinite soluzioni
        raise bad
    a, b, c, d, e, f = vt[-1]
    det = b * b - 4 * a * c
    if det >= -1e-9:                                     # iperbole o parabola
        raise bad
    x0, y0 = (2 * c * d - b * e) / det, (2 * a * e - b * d) / det
    values, vectors = np.linalg.eigh(np.array([[a, b / 2], [b / 2, c]]))
    squared = -(f + (d * x0 + e * y0) / 2) / values
    if not (squared > 0).all():
        raise bad
    axes = np.sqrt(squared) * scale
    major = int(np.argmax(axes))
    long, short = float(axes[major]), float(axes[1 - major])
    if short < long * MIN_AXIS_RATIO or long > 3 * scale:  # troppo schiacciata, o punti su un arco corto
        raise bad
    vx, vy = vectors[:, major]
    angle = math.degrees(math.atan2(vy, vx)) % 180.0
    return Disc(float(mean[0] + x0 * scale), float(mean[1] + y0 * scale), long, short, angle)
