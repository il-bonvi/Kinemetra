"""Tema dell'app: token → palette + un solo stylesheet + font di sistema."""

from __future__ import annotations

import tempfile
from pathlib import Path

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from kinemetra.ui.theme import motion  # noqa: F401  (si importa come `theme.motion`)
from kinemetra.ui.theme.qss import build
from kinemetra.ui.theme.tokens import DARK, LIGHT, Tokens, mix  # noqa: F401

_current: Tokens = DARK


def tokens() -> Tokens:
    """Token attivi (per i pochi disegni a mano che non passano dal QSS)."""
    return _current


def palette(t: Tokens) -> QPalette:
    pal = QPalette()
    R = QPalette.ColorRole
    for role, color in [
        (R.Window, t.bg), (R.WindowText, t.testo), (R.Base, t.incavo), (R.AlternateBase, t.superficie),
        (R.Text, t.testo), (R.Button, t.superficie), (R.ButtonText, t.testo), (R.ToolTipBase, t.superficie),
        (R.ToolTipText, t.testo), (R.Highlight, t.accento), (R.HighlightedText, t.su_accento),
        (R.Mid, t.linea_forte), (R.Midlight, t.linea), (R.Dark, t.incavo), (R.Light, t.linea_forte),
        (R.PlaceholderText, t.testo_3), (R.Link, t.accento), (R.BrightText, t.testo),
    ]:
        pal.setColor(role, QColor(color))
    for role in (R.WindowText, R.Text, R.ButtonText):
        pal.setColor(QPalette.ColorGroup.Disabled, role, QColor(t.testo_3))
    return pal


_ARROW = ('<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><path d="{d}" fill="{c}"/></svg>')


def _icons(t: Tokens) -> dict[str, str]:
    """Frecce degli spinbox come SVG nella cartella temporanea (il QSS vuole file)."""
    try:
        folder = Path(tempfile.gettempdir()) / f"kinemetra-tema-{t.nome}"
        folder.mkdir(exist_ok=True)
        out = {}
        for name, d in (("arrow_up", "M1 6 L4 2 L7 6 Z"), ("arrow_down", "M1 2 L4 6 L7 2 Z")):
            f = folder / f"{name}.svg"
            f.write_text(_ARROW.format(d=d, c=t.testo_2), encoding="utf-8")
            out[name] = f.as_posix()
        f = folder / "check.svg"
        f.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12"><path d="M2.2 6.4 L4.9 9 L9.8 3.2"'
                     f' fill="none" stroke="{t.su_accento}" stroke-width="1.8" stroke-linecap="square"/></svg>',
                     encoding="utf-8")
        out["check"] = f.as_posix()
        return out
    except OSError:
        return {}


def apply(app: QApplication, t: Tokens = DARK) -> None:
    """Applica il tema a tutta l'app: Fusion come base, palette dai token, QSS, font di sistema."""
    global _current
    _current = t
    app.setStyle("Fusion")
    app.setPalette(palette(t))
    font = QFont()
    font.setFamilies(list(t.font_ui))
    font.setPixelSize(t.fs_m)
    app.setFont(font)
    app.setStyleSheet(build(t, _icons(t)))
    try:
        import pyqtgraph as pg
        pg.setConfigOptions(foreground=t.testo_2, antialias=True)
    except ImportError:
        pass


def tabular(widget: QWidget) -> None:
    """Cifre a larghezza fissa (tempi, angoli, velocità) se Qt ≥ 6.7 le offre."""
    f = widget.font()
    try:
        f.setFeature(QFont.Tag("tnum"), 1)
    except (AttributeError, TypeError, ValueError):
        return
    widget.setFont(f)
