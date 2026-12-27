"""Icone vettoriali disegnate in codice (griglia 24×24, tratto 1,8): nitide a ogni scala e nei colori del tema.

`icon(nome)` dà una QIcon con il colore giusto per normale, acceso (spuntato), passaggio del mouse e disabilitato."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from kinemetra.ui import theme

STROKE = 1.8


def _poly(p: QPainter, pts: list[tuple[float, float]], fill: bool = True) -> None:
    poly = QPolygonF([QPointF(x, y) for x, y in pts])
    p.drawPolygon(poly) if fill else p.drawPolyline(poly)


def _line(p: QPainter, x1, y1, x2, y2) -> None:
    p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _first(p, c):               # |◀
    _line(p, 6, 6, 6, 18)
    _poly(p, [(18, 6), (9, 12), (18, 18)])


def _last(p, c):                # ▶|
    _line(p, 18, 6, 18, 18)
    _poly(p, [(6, 6), (15, 12), (6, 18)])


def _step(p, c, d: int, doubled: bool) -> None:
    """Chevron ‹ › (un frame) o doppio « » (dieci frame)."""
    xs = (7.5, 13.5) if doubled else (9.5,)
    for x in xs:
        a, b = (x + 5, x) if d < 0 else (x, x + 5)
        _poly(p, [(a, 6), (b, 12), (a, 18)], fill=False)


def _play(p, c):
    _poly(p, [(8, 5.5), (19, 12), (8, 18.5)])


def _pause(p, c):
    p.drawRoundedRect(QRectF(6.5, 5.5, 4, 13), 1, 1)
    p.drawRoundedRect(QRectF(13.5, 5.5, 4, 13), 1, 1)


def _minus(p, c):
    _line(p, 6, 12, 18, 12)


def _plus(p, c):
    _line(p, 6, 12, 18, 12)
    _line(p, 12, 6, 12, 18)


def _scissors(p, c):
    p.drawEllipse(QPointF(7, 17.5), 2.8, 2.8)
    p.drawEllipse(QPointF(17, 17.5), 2.8, 2.8)
    _line(p, 8.6, 15.2, 17.5, 4.5)
    _line(p, 15.4, 15.2, 6.5, 4.5)


def _analysis(p, c):            # andamento di un angolo nel tempo
    _poly(p, [(3, 13), (7.5, 13), (10.5, 5.5), (14, 19), (16.5, 11), (21, 11)], fill=False)


def _pencil(p, c):
    _poly(p, [(5, 19), (5.8, 15.2), (16.5, 4.5), (19.5, 7.5), (8.8, 18.2)], fill=False)
    _line(p, 14.5, 6.5, 17.5, 9.5)


def _barbell(p, c):
    _line(p, 2.5, 12, 21.5, 12)
    for x, h in ((6, 6.5), (9, 4.5), (18, 6.5), (15, 4.5)):
        _line(p, x, 12 - h, x, 12 + h)


def _sliders(p, c):
    for y, x in ((7, 9), (12, 15), (17, 8)):
        _line(p, 4, y, 20, y)
        p.save()
        p.setBrush(p.pen().color())
        p.drawEllipse(QPointF(x, y), 2.2, 2.2)
        p.restore()


def _padlock(p, closed: bool) -> None:
    p.drawRoundedRect(QRectF(5.5, 11, 13, 9.5), 2, 2)
    path = QPainterPath(QPointF(8.5, 11))
    path.lineTo(8.5, 8)
    path.arcTo(QRectF(8.5, 4, 7, 8), 180, -180)
    path.lineTo(15.5, 11 if closed else 8.5)      # aperto: l'archetto non entra nel corpo
    p.drawPath(path)
    _line(p, 12, 14.5, 12, 17)


_DRAW: dict[str, Callable] = {
    "lock": lambda p, c: _padlock(p, True), "unlock": lambda p, c: _padlock(p, False),
    "first": _first, "last": _last, "prev": lambda p, c: _step(p, c, -1, False),
    "next": lambda p, c: _step(p, c, 1, False), "prev10": lambda p, c: _step(p, c, -1, True),
    "next10": lambda p, c: _step(p, c, 1, True), "play": _play, "pause": _pause, "minus": _minus, "plus": _plus,
    "cut": _scissors, "analysis": _analysis, "correct": _pencil, "barbell": _barbell,
    "appearance": _sliders,
}
_cache: dict[tuple, QIcon] = {}


def pixmap(name: str, color: str, size: int = 24, dpr: float = 2.0) -> QPixmap:
    px = QPixmap(int(size * dpr), int(size * dpr))
    px.setDevicePixelRatio(dpr)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 24, size / 24)
    pen = QPen(QColor(color), STROKE, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(QColor(color) if name in ("first", "last", "play", "pause") else Qt.BrushStyle.NoBrush)
    _DRAW[name](p, color)
    p.end()
    return px


def icon(name: str, size: int = 24) -> QIcon:
    t = theme.tokens()
    key = (name, size, t.nome)
    if key not in _cache:
        ic = QIcon()
        for mode, state, color in ((QIcon.Mode.Normal, QIcon.State.Off, t.testo), (QIcon.Mode.Normal, QIcon.State.On, t.accento),
                                   (QIcon.Mode.Active, QIcon.State.Off, t.testo), (QIcon.Mode.Active, QIcon.State.On, t.accento),
                                   (QIcon.Mode.Disabled, QIcon.State.Off, t.testo_3)):
            ic.addPixmap(pixmap(name, color, size), mode, state)
        _cache[key] = ic
    return _cache[key]
