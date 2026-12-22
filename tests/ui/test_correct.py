"""Scheda Correggi: spostare, confermare, nascondere, interpolare, annullare; salvataggio accanto al video."""

import json

import numpy as np
import pytest
from conftest import needs_ffmpeg
from test_analysis import _open, _wait, win  # noqa: F401  (win è una fixture)

from kinemetra.corrections import AUTO, CONFIRMED, CORRECTED, corrections_path, load_corrections
from kinemetra.pose.skeleton import INDEX
from kinemetra.ui.appearance_link import load_look, look_path

ANKLE = INDEX["l_ankle"]


def _analyzed(win, clip):  # noqa: F811
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.analyze()
    _wait(win)
    return win.correct


def _pts(win, frame):  # noqa: F811
    return win.analysis.analysis.proc.points[frame, ANKLE, :2]


@needs_ffmpeg
def test_fill_interval_from_a_or_b(win, clip):  # noqa: F811
    cr = _analyzed(win, clip)
    cr.on_frame(10)
    win.view.editor.moved.emit("l_ankle", 76.0, 106.0)          # B: punto corretto
    cr.mark("B")
    cr.on_frame(4)
    cr.fill_from("A")                                           # A non segnato: avvisa
    assert cr.corr.point(5, "l_ankle") is None
    cr.mark("A")
    assert win.correct_panel.fill_a.isEnabled() and win.correct_panel.fill_b.isEnabled()
    cr.fill_from("B")                                           # tutti come in B
    assert all(cr.corr.point(f, "l_ankle") == pytest.approx((76.0, 106.0), abs=0.01) for f in range(4, 11))
    cr.undo()
    assert cr.corr.point(7, "l_ankle") is None and cr.corr.point(10, "l_ankle") is not None


@needs_ffmpeg
def test_confirm_range_and_pending(win, clip):  # noqa: F811
    cr = _analyzed(win, clip)
    cr.on_frame(2)
    win.view.editor.moved.emit("l_ankle", 70.0, 98.0)
    cr.mark("A")
    cr.on_frame(8)
    cr.mark("B")
    cr.confirm_range()
    assert [cr.corr.status(f) for f in (1, 2, 5, 8, 9)] == ["auto", "confirmed", "confirmed", "confirmed", "auto"]
    cr.on_frame(12)
    win.view.editor.moved.emit("l_ankle", 71.0, 99.0)
    cr.confirm_pending()
    assert cr.corr.status(12) == "confirmed" and not cr.corr.frames("corrected")


@needs_ffmpeg
def test_move_confirm_restore_and_persist(win, clip):  # noqa: F811
    cr = _analyzed(win, clip)
    cr.on_frame(10)
    win.view.editor.moved.emit("l_ankle", 70.0, 98.0)
    assert cr.corr.point(10, "l_ankle") == (70.0, 98.0) and cr.corr.status(10) == CORRECTED
    assert tuple(_pts(win, 10)) == (70.0, 98.0)                         # esatto, anche col filtro
    assert not win.analysis.analysis.proc.unreliable[10, ANKLE]
    assert corrections_path(win.working).is_file()
    assert "Corretto" in win.correct_panel.status.text()
    assert win.view.editor.marks == {"l_ankle": "corrected"}

    cr.confirm_toggle()
    assert cr.corr.status(10) == CONFIRMED and "Togli" in win.correct_panel.confirm.text()
    cr.restore_frame()
    assert cr.corr.status(10) == AUTO and np.allclose(_pts(win, 10), (75, 100), atol=0.5)

    cr.corr.move(10, "l_ankle", (1, 1), (75, 100))                      # un'altra correzione, poi si riapre il video
    cr._commit("prova")
    _open(win, clip)
    assert win.correct.corr.point(10, "l_ankle") == (1, 1)              # ricaricata dal file accanto al video


@needs_ffmpeg
def test_occluded_and_interpolate_and_undo(win, clip):  # noqa: F811
    cr = _analyzed(win, clip)
    seen = []
    cr.seek_requested.connect(seen.append)
    cr.on_frame(4)
    win.view.editor.moved.emit("l_ankle", 70.0, 98.0)
    cr.on_frame(10)
    win.view.editor.moved.emit("l_ankle", 76.0, 106.0)
    win.view.editor.selected.emit(["l_ankle"])
    cr.set_occluded(True)
    assert cr.corr.is_occluded(10, "l_ankle") and win.view.editor.marks == {"l_ankle": "occluded"}
    assert cr.corr.point(10, "l_ankle") == pytest.approx((76.0, 106.0), abs=0.01)   # il punto non si sposta

    cr.interpolate_prev()
    assert cr.corr.point(7, "l_ankle") == pytest.approx((73.0, 102.0), abs=0.01)
    assert all(cr.corr.is_interpolated(f, "l_ankle") for f in range(5, 10))
    cr.undo()                                                           # un solo annulla per tutta l'interpolazione
    assert seen and all(cr.corr.point(f, "l_ankle") is None for f in range(5, 10))
    assert cr.corr.point(4, "l_ankle") is not None
    cr.redo()
    assert cr.corr.point(7, "l_ankle") is not None


@needs_ffmpeg
def test_interpolate_needs_correction_in_this_frame(win, clip):  # noqa: F811
    cr = _analyzed(win, clip)
    cr.on_frame(4)
    win.view.editor.moved.emit("l_ankle", 70.0, 98.0)
    cr.on_frame(10)
    win.view.editor.selected.emit(["l_ankle"])
    msgs = []
    cr.message.connect(msgs.append)
    cr.interpolate_prev()                                               # frame 10 non corretto: avvisa
    assert msgs and "Sposta prima" in msgs[-1] and cr.corr.point(7, "l_ankle") is None


@needs_ffmpeg
def test_editing_follows_the_tab_and_needs_an_analysis(win, clip):  # noqa: F811
    win.show_panel(win.correct_panel)
    assert not win.view.editor.enabled                                  # senza analisi non si modifica
    _analyzed(win, clip)
    win.show_panel(win.panel)
    win.show_panel(win.correct_panel)
    assert win.view.editor.enabled and win.correct_panel.edit.isChecked()
    win.close_panel()                                                   # pannello chiuso: niente trascinamento
    assert not win.view.editor.enabled


@needs_ffmpeg
def test_reviewed_frames_list_timeline_and_navigation(win, clip):  # noqa: F811
    cr = _analyzed(win, clip)
    got = []
    cr.reviewed_changed.connect(lambda conf, pend: got.append((list(conf), list(pend))))
    seen = []
    cr.seek_requested.connect(seen.append)
    for f in (4, 10, 20):
        cr.on_frame(f)
        win.view.editor.moved.emit("l_ankle", 70.0 + f, 98.0)
    cr.on_frame(10)
    cr.confirm_toggle()
    assert got[-1] == ([10], [4, 20])                                  # verde: 10; arancione: 4 e 20
    assert win.timeline._confirmed == [10] and win.timeline._pending == [4, 20]
    assert not win.timeline.grab().isNull()                            # le tacche si disegnano

    lst = win.correct_panel.frames
    assert [lst.item(i).text() for i in range(lst.count())] == [
        "Frame 5 · da confermare · 1 punto", "Frame 11 · confermato · 1 punto",
        "Frame 21 · da confermare · 1 punto"]
    assert lst.currentItem().text().startswith("Frame 11")             # evidenzia il frame corrente
    lst.itemClicked.emit(lst.item(2))
    assert seen[-1] == 20

    assert cr._index == 20                                             # il clic ha portato il player al frame 21
    cr.goto_neighbor(-1)
    assert seen[-1] == 10
    cr.goto_neighbor(-1)
    assert seen[-1] == 4
    cr.goto_neighbor(1)
    assert seen[-1] == 10
    cr.goto_neighbor(1)
    assert seen[-1] == 20
    msgs = []
    cr.message.connect(msgs.append)
    cr.goto_neighbor(1)                                                # dopo l'ultimo: avvisa
    assert msgs and "Nessun altro" in msgs[-1]


def test_timeline_reset_clears_review_marks():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from kinemetra.ui.timeline import Timeline

    QApplication.instance() or QApplication([])
    t = Timeline()
    t.resize(600, 54)
    t.set_length(1000)
    t.set_reviewed([1, 2, 3], [500])
    assert not t.grab().isNull()
    t.set_length(50)                                                   # altro video
    assert t._confirmed == [] and t._pending == []


@needs_ffmpeg
def test_fill_interval_many_points_single_undo(win, clip):  # noqa: F811
    cr = _analyzed(win, clip)
    names = ["l_ankle", "l_heel", "l_toe"]
    cr.on_frame(10)
    for k, name in enumerate(names):
        win.view.editor.moved.emit(name, 70.0 + k, 100.0 + k)
    cr.mark("B")
    cr.on_frame(4)
    cr.mark("A")
    win.view.editor.selected.emit(names)
    cr.fill_from("B")
    for k, name in enumerate(names):
        assert all(cr.corr.point(f, name) == pytest.approx((70.0 + k, 100.0 + k), abs=0.01) for f in range(4, 11))
    cr.undo()                                                   # un solo annulla per i tre punti
    assert all(cr.corr.point(7, n) is None and cr.corr.point(10, n) is not None for n in names)


@needs_ffmpeg
def test_hidden_curves_are_saved_with_the_video(win, clip):  # noqa: F811
    _analyzed(win, clip)
    panel, path = win.analysis_panel, look_path(win.working)
    key = sorted(panel.visible_keys())[0]
    panel.set_curve_visible(key, False)
    assert json.loads(path.read_text(encoding="utf-8"))["hidden_curves"] == [key]
    panel.set_hidden_curves(set())                  # come dopo un altro video
    load_look(win)
    assert key not in panel.visible_keys() and panel.hidden_curves == {key}
    win.analysis.recompute()                        # anche ricalcolando resta spenta
    assert key not in panel.visible_keys()
    assert json.loads(path.read_text(encoding="utf-8"))["hidden_curves"] == [key]


@needs_ffmpeg
def test_review_marks_show_as_soon_as_the_video_opens(win, clip):  # noqa: F811
    cr = _analyzed(win, clip)
    cr.on_frame(4)
    win.view.editor.moved.emit("l_ankle", 70.0, 98.0)
    video = win.working
    _open(win, video)                                                  # riapertura, senza toccare niente
    assert win.timeline._pending == [4]
