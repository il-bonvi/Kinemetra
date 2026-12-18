"""Scheda Correggi: spostare, confermare, nascondere, interpolare, annullare; salvataggio accanto al video."""

import numpy as np
import pytest
from conftest import needs_ffmpeg
from test_analysis import _open, _wait, win  # noqa: F401  (win è una fixture)

from kinemetra.corrections import AUTO, CONFIRMED, CORRECTED, corrections_path, load_corrections
from kinemetra.pose.skeleton import INDEX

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
    win.view.editor.selected.emit("l_ankle")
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
    win.view.editor.selected.emit("l_ankle")
    msgs = []
    cr.message.connect(msgs.append)
    cr.interpolate_prev()                                               # frame 10 non corretto: avvisa
    assert msgs and "Sposta prima" in msgs[-1] and cr.corr.point(7, "l_ankle") is None


@needs_ffmpeg
def test_editing_follows_the_tab_and_needs_an_analysis(win, clip):  # noqa: F811
    idx = win.tabs.indexOf(win.tabs.widget(2))                          # Tagli, Analisi, Correggi
    win.tabs.setCurrentIndex(idx)
    assert not win.view.editor.enabled                                  # senza analisi non si modifica
    _analyzed(win, clip)
    win.tabs.setCurrentIndex(0)
    win.tabs.setCurrentIndex(idx)
    assert win.view.editor.enabled and win.correct_panel.edit.isChecked()
    win.tabs.setCurrentIndex(0)
    assert not win.view.editor.enabled
