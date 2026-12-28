"""Tema: token → QSS/palette, movimento, componenti del kit."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import re  # noqa: E402

from PySide6.QtWidgets import QApplication, QLabel, QPushButton  # noqa: E402

from kinemetra.ui import theme  # noqa: E402
from kinemetra.ui.kit import Button, Field, Panel, Section, set_variant  # noqa: E402
from kinemetra.ui.theme import DARK, LIGHT, build, mix  # noqa: E402

app = QApplication.instance() or QApplication([])


def test_mix_endpoints():
    assert mix("#000000", "#ffffff", 0) == "#000000"
    assert mix("#000000", "#ffffff", 1) == "#ffffff"
    assert mix("#000000", "#ffffff", 0.5) == "#808080"


def test_qss_has_no_unresolved_tokens_and_uses_small_radii():
    for t in (DARK, LIGHT):
        qss = build(t)
        assert "$" not in qss
        assert t.accento in qss and t.linea in qss
        radii = {int(r) for r in re.findall(r"border-radius:\s*(\d+)px", qss)}
        assert radii <= {t.r_s, t.r_m, t.r_l, 0}
    assert "gradient" not in build(DARK) and "shadow" not in build(DARK)


def test_apply_sets_palette_and_stylesheet():
    theme.apply(app, DARK)
    assert app.palette().window().color().name() == DARK.bg
    assert app.palette().highlight().color().name() == DARK.accento
    assert DARK.accento in app.styleSheet()
    assert theme.tokens() is DARK


def test_reduced_motion_env(monkeypatch):
    monkeypatch.setenv("KINEMETRA_NO_MOTION", "1")
    assert theme.motion.reduced()
    monkeypatch.delenv("KINEMETRA_NO_MOTION")
    assert not theme.motion.reduced()


def test_button_variants():
    b = Button("Ok", "primary")
    assert b.variant == "primary"
    b.variant = "ghost"
    assert b.property("variant") == "ghost"
    plain = QPushButton("x")
    set_variant(plain, "primary")
    assert plain.property("variant") == "primary"
    try:
        set_variant(plain, "enorme")
    except ValueError:
        pass
    else:
        raise AssertionError("variante sconosciuta accettata")


def test_panel_title_visibility():
    assert not Panel().title.isVisible() and Panel("Titolo").title.text() == "Titolo"
    p = Panel("T")
    p.add(QLabel("corpo"))


def test_field_label_floats_with_text(monkeypatch):
    monkeypatch.setenv("KINEMETRA_NO_MOTION", "1")
    f = Field("Atleta")
    f.show()
    rest = f.label.y()
    f.setText("Mario")
    assert f.label.y() < rest and f.text() == "Mario"
    f.setText("")
    assert f.label.y() == rest


def test_section_animated_open_close(monkeypatch):
    from PySide6.QtCore import QElapsedTimer
    from PySide6.QtTest import QTest

    def settle():
        """Fino a fine animazione: dopo tanti test gli eventi sono lenti, un'attesa fissa non basta."""
        clock = QElapsedTimer()
        clock.start()
        while sec._anim is not None and clock.elapsed() < 10_000:
            QTest.qWait(20)

    monkeypatch.delenv("KINEMETRA_NO_MOTION", raising=False)
    sec = Section("Prova", opened=False)
    sec.add(QLabel("x"))
    sec.show()
    sec.head.click()
    assert sec.body.isVisible()               # si apre subito, poi cresce
    settle()
    assert sec.body.maximumHeight() > 10_000   # a fine corsa nessun tetto
    sec.head.click()
    settle()
    assert not sec.body.isVisible()
