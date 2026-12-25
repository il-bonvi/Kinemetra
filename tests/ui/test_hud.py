"""Palette dei comandi, HUD, barra flottante e striscia di avanzamento."""

from test_analysis import win  # noqa: F401  (win è una fixture)

from kinemetra.ui import progress_strip as ps
from kinemetra.ui.command_palette import collect, search


def test_states_and_suggestion():
    assert ps.suggestion(False, False, 0) is None
    assert ps.suggestion(True, False, 0) == ("Analizza  [Ctrl+R]", "analyze")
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
    assert win.editor.topbar.primary.text() == "Analizza\n[Ctrl+R]"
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


def test_sparkline_reduce_and_column(win):  # noqa: F811
    import numpy as np
    from kinemetra.ui.spark_delegate import SERIES, reduce
    v = np.sin(np.linspace(0, 6, 1000))
    r = reduce(v)
    assert len(r) == 80 and abs(np.nanmax(r) - 1) < 0.1
    assert len(reduce(np.arange(10.0))) == 10
    win.analysis_panel.set_result({"ginocchio": "#ff0000"}, {}, {"ginocchio": v})
    t = win.analysis_panel.table
    assert t.columnCount() == 5 and t.item(0, 4).data(SERIES) is not None


def test_panels_share_one_width(win):  # noqa: F811
    from PySide6.QtTest import QTest
    win.resize(900, 640)
    win.show()
    win.show_editor()
    widths = set()
    for i in range(5):
        win.editor.show_tool(i)
        QTest.qWait(500)
        widths.add(win.side.width())
    assert len(widths) == 1


def test_go_home_is_idempotent_and_back_to_video(win):  # noqa: F811
    win.show_library()
    win.go_home()
    assert win.stack.currentWidget() is win.library          # File → Libreria in Libreria: resta lì
    win.working = "x.mp4"
    win.back_to_video()
    assert win.stack.currentWidget() is win.editor_room


def test_menu_bar_follows_room(win):  # noqa: F811
    def visible():
        return {a.text().replace("&", "") for a in win.menuBar().actions() if a.isVisible()}

    win.show_library()
    assert "Correggi" not in visible() and "Riproduzione" not in visible() and "File" in visible()
    space = next(a for a in win.actions() if a.text() == "Riproduci / pausa")
    assert not space.isEnabled()                                # nemmeno la scorciatoia scatta in Libreria
    pal = next(a for a in win.actions() if a.text().startswith("Palette"))
    assert pal.isEnabled()
    win.show_editor()
    assert {"Correggi", "Riproduzione", "Analisi"} <= visible() and space.isEnabled()


def test_side_choice_is_relative_to_camera():
    from kinemetra.ui.overlay_style import OverlayStyle
    st = OverlayStyle(side="near")
    assert st.at_frame(0, "left").side == "left" and st.at_frame(0, "right").side == "right"
    assert OverlayStyle(side="far").at_frame(0, "left").side == "right"
    assert OverlayStyle(side="far").at_frame(0, "right").side == "left"
    assert OverlayStyle(side="far").at_frame(0, None).side is None       # senza analisi si vede tutto
    assert OverlayStyle(side="far").at_frame(0, "left").hides_side("l_knee")


def test_graph_legend_toggles_curves(win):  # noqa: F811
    import numpy as np
    from PySide6.QtTest import QTest
    v = {"ginocchio": np.arange(10.0), "anca": np.arange(10.0)}
    un = {k: np.zeros(10, bool) for k in v}
    win.analysis_panel.set_result(win.graph.colors(list(v)), {}, v)
    win.graph.set_data(v, un, 25.0, {"ginocchio", "anca"})
    assert len(win.graph.curve_legend._chips) == 2
    win.graph.curve_legend._chips[0].click()
    QTest.qWait(50)
    assert win.analysis_panel.visible_keys() == {"anca"}


def test_graph_toggle_and_angle_toggles_in_appearance(win):  # noqa: F811
    import numpy as np
    from PySide6.QtTest import QTest
    v = {"busto": np.arange(10.0), "ginocchio": np.arange(10.0)}
    win.analysis_panel.set_result(win.graph.colors(list(v)), {}, v)
    win.graph.set_data(v, {k: np.zeros(10, bool) for k in v}, 25.0, set(v))
    assert len(win.appearance.angle_toggles._chips) == 2           # la lista è in Aspetto
    win.appearance.angle_toggles._chips[0].click()
    QTest.qWait(50)
    assert win.analysis_panel.visible_keys() == {"ginocchio"}
    win.appearance.graph_check.setChecked(False)
    assert win.show_graph is False and not win.graph.isVisibleTo(win)
    win.toggle_graph()
    assert win.show_graph is True and win.appearance.graph_check.isChecked()


def test_side_choice_merges_far_mode():
    from kinemetra.ui.appearance_panel import AppearancePanel
    ap = AppearancePanel()
    ap.side.setCurrentIndex(ap.side.findData("ranges"))
    st = ap.style()
    assert st.side is None and st.far_mode == "ranges"
    ap.side.setCurrentIndex(ap.side.findData(None))
    assert ap.style().far_mode == "always"
    ap.set_style(ap.style().__class__(side=None, far_mode="never"))   # stile vecchio: lontano nascosto = solo vicino
    assert ap.side.currentData() == "near"
