"""Palette dei comandi, HUD, barra flottante e striscia di avanzamento."""

from test_analysis import win  # noqa: F401  (win è una fixture)

from kinemetra.ui import progress_strip as ps
from kinemetra.ui.command_palette import collect, search


def test_states_and_suggestion():
    assert ps.suggestion(False, False, 0) is None
    assert ps.suggestion(True, False, 0) == ("Analizza", "analyze")
    assert ps.suggestion(True, True, 3)[1] == "confirm"
    assert ps.suggestion(True, True, 0)[1] == "export"
    st = ps.states(True, True, 2, 1)
    assert st["Analisi"] == "done" and st["Correggi"] == "review" and st["Esporta"] == "todo"
    assert ps.states(False, False, 0, 0)["Apri"] == "todo"


def test_palette_collects_and_searches(win):  # noqa: F811
    entries = collect(win.menuBar())
    labels = [t for t, _a in entries]
    assert any("Palette dei comandi" in t for t in labels)
    assert search(entries, "palette comandi")
    assert not search(entries, "zzzxxq")


def test_hud_toggle_and_topbar(win):  # noqa: F811
    assert not win.editor.topbar.primary.isVisibleTo(win.editor.topbar)
    win.toggle_hud()
    assert win.hud.shown_by_user is False
    win.toggle_hud()
    assert win.hud.shown_by_user is True
    win.editor.topbar.set_progress(True, False, 0, 0)
    assert win.editor.topbar.primary.text() == "Analizza"
    win.editor.topbar.set_progress(True, True, 0, 4)
    assert "4" in win.editor.topbar.primary.text()
    assert not win.ctx_bar.isVisible()


def test_palette_mouse_and_dismiss(win):  # noqa: F811
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    win.show()
    win.palette.open()
    assert win.palette.isVisible() and win.palette.list.count()
    QTest.keyClick(win.palette.edit, Qt.Key.Key_Escape)
    assert not win.palette.isVisible()
    win.palette.open()
    QTest.mouseClick(win.editor.topbar.context, Qt.MouseButton.LeftButton)
    assert not win.palette.isVisible()
    win.palette.open()
    win.palette.edit.setText("schermo intero")
    it = win.palette.list.item(0)
    fs = win.isFullScreen()
    QTest.mouseClick(win.palette.list.viewport(), Qt.MouseButton.LeftButton, pos=win.palette.list.visualItemRect(it).center())
    QTest.qWait(80)
    assert not win.palette.isVisible() and win.isFullScreen() != fs
    win.showNormal()


def test_speed_custom_ends_on_outside_click(win):  # noqa: F811
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    win.show()
    c = win.transport._speed
    c._begin_custom()
    assert c.isEditable()
    QTest.mouseClick(win.editor.topbar.context, Qt.MouseButton.LeftButton)
    QTest.qWait(80)
    assert not c.isEditable()
