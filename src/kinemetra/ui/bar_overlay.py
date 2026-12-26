"""Traiettoria del bilanciere sul video: cosa mostrare in un frame e come disegnarlo.

Lo stesso codice per la vista, il confronto e il video esportato. La traiettoria vale per rep: fuori
dalle rep non si disegna nulla.
"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

from kinemetra.ui.overlay_style import OverlayStyle

_LINES = {"solid": Qt.PenStyle.SolidLine, "dash": Qt.PenStyle.DashLine}
_DOTS = [0.01, 2.2]      # pallini tondi: tratto quasi nullo con punte arrotondate, in multipli dello spessore


def _ring(size, i: int):
    """(semiasse lungo, corto, angolo) del frame: da un'ellisse (n, 3) o da un diametro (n,)."""
    if size is None:
        return 0.0, 0.0, 0.0
    v = np.asarray(size[i], dtype=float)
    if not np.isfinite(v).all():
        return 0.0, 0.0, 0.0
    return (float(v) / 2, float(v) / 2, 0.0) if v.ndim == 0 else tuple(float(x) for x in v)


def bar_shape(xy, size, index: int, span, style: OverlayStyle):
    """(percorso, posizione del disco, ellisse, punta) per il frame `index`, o None.

    `xy` (n, 2) e `size` (ellissi (n, 3) o diametri (n,)) sono per frame del video,
    `span` = (inizio, fine) della rep."""
    grow = style.bar_path == "grow"
    if (style.bar_path == "off" and not style.bar_disc) or span is None or not span[0] <= index <= span[1]:
        return None
    if index >= len(xy):
        return None
    path = None if style.bar_path == "off" else xy[span[0]:(index if grow else span[1]) + 1]
    here = tuple(xy[index]) if np.isfinite(xy[index]).all() else None
    dot = here if grow and style.bar_dot and not style.bar_disc else None
    return path, here if style.bar_disc else None, _ring(size, index), dot


def paint_bar(p: QPainter, to_widget, path, current, ring, marks=(), style: OverlayStyle | None = None,
              dot=None) -> None:
    """Percorso (pixel del video), disco (ellisse, o diametro se `ring` è un numero), punta della
    traiettoria e punti di scala."""
    st = style or OverlayStyle()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    color = QColor(st.bar_color)
    color.setAlpha(int(255 * min(1.0, max(0.0, st.bar_opacity))))
    pen = QPen(color, st.bar_width, _LINES.get(st.bar_stroke, Qt.PenStyle.SolidLine),
               Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    if st.bar_stroke == "dot":
        pen.setDashPattern(_DOTS)
    p.setBrush(Qt.BrushStyle.NoBrush)
    if path is not None:
        line, pen_down = QPainterPath(), False       # un solo tracciato: il tratteggio resta regolare
        for x, y in path:
            if not (np.isfinite(x) and np.isfinite(y)):
                pen_down = False
                continue
            q = to_widget(x, y)
            line.lineTo(q) if pen_down else line.moveTo(q)
            pen_down = True
        p.setPen(pen)
        p.drawPath(line)
    if current is not None and np.isfinite(current).all():
        c = to_widget(*current)
        k = to_widget(1.0, 0.0).x() - to_widget(0.0, 0.0).x()  # unita' del disegno per pixel video
        a, b, angle = (ring / 2, ring / 2, 0.0) if np.isscalar(ring) else ring
        p.setPen(pen)
        p.save()
        p.translate(c)
        p.rotate(angle)                       # in coordinate immagine, come nell'editor
        p.drawEllipse(QPointF(0, 0), max(a * k, 4.0), max(b * k, 4.0))
        p.restore()
        p.drawEllipse(c, 2.5, 2.5)
    if dot is not None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawEllipse(to_widget(*dot), st.bar_width * 1.6, st.bar_width * 1.6)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(255, 230, 60), 2))
    pts: list[QPointF] = [to_widget(x, y) for x, y in marks]
    for q in pts:
        p.drawEllipse(q, 4, 4)
    if len(pts) == 2:
        p.drawLine(pts[0], pts[1])
