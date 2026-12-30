from pathlib import Path

import pytest
from PySide6.QtCore import QFile, Qt
from PySide6.QtWidgets import QDialog

from test_analysis import _open, _wait, win  # noqa: F401

from kinemetra import repair
from kinemetra.ui.reset_analysis import ResetDialog, analysis_files, reset_analysis


def test_only_analysis_files_of_this_video(tmp_path):
    video = tmp_path / "a.kinemetra.mp4"
    mine = ["a.kinemetra.npz", "a.kinemetra.json", "a.kinemetra.reps.json", "a.kinemetra.npz.bak"]
    other = [video.name, "a.kinemetra.angles.csv", "a.kinemetra_t01.kinemetra.npz",
             "b.kinemetra.json", "catalogo.json"]
    for name in mine + other:
        (tmp_path / name).write_text("x")
    assert sorted(f.name for f, _ in analysis_files(video)) == sorted(mine)


def test_confirm_needs_the_word(qtbot, tmp_path):
    d = ResetDialog(tmp_path / "a.mp4", [])
    qtbot.addWidget(d)
    assert not d.confirm.isEnabled()
    qtbot.keyClick(d.edit, Qt.Key.Key_Return)
    assert d.result() == 0
    d.edit.setText("azzera")
    assert not d.confirm.isEnabled()
    d.edit.setText("AZZERA")
    assert d.confirm.isEnabled()


def test_reset_leaves_window_without_analysis(win, clip, monkeypatch):
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(*win.analysis._boxes[0][:2] + 5)
    an.analyze()
    _wait(win)
    video = win.working
    assert an.analysis is not None and analysis_files(video)
    monkeypatch.setattr(ResetDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(QFile, "moveToTrash", staticmethod(lambda p: (Path(p).unlink(), True)[1]))
    reset_analysis(win)
    _wait(win)
    assert video.is_file() and an.analysis is None and an.result is None
    assert not analysis_files(video)


@pytest.mark.parametrize("enabled", [True, False])
def test_first_analysis_repairs_only_if_enabled(win, clip, monkeypatch, enabled):
    calls = []
    monkeypatch.setattr(repair, "repair", lambda *a, **k: (calls.append(1), (0, 0))[1])
    _open(win, clip)
    an = win.analysis
    an.panel.auto_repair.setChecked(enabled)
    an.start_pick()
    _wait(win)
    an._on_click(*an._boxes[0][:2] + 5)
    an.analyze()
    _wait(win)
    assert an.analysis is not None and len(calls) == int(enabled)
