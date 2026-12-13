import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")

from PySide6.QtWidgets import QApplication

from kinemetra.ingest import probe
from kinemetra.ui.main_window import MainWindow

from conftest import needs_ffmpeg


@pytest.fixture
def win():
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    yield w
    w.player.close()


def _open(win, path):
    win.open_path(str(path))
    win._worker.wait()
    QApplication.processEvents()  # consegna i segnali del thread


@needs_ffmpeg
def test_open_step_marks_and_export(win, clip):
    _open(win, clip)
    p = win.player
    assert p.loaded and p.n_frames == 50 and p.index == 0
    p.step(10)
    win.set_in()
    p.step(14)
    win.set_out()
    assert (win.mark_in, win.mark_out) == (10, 24)
    win.add_segment()
    assert len(win.segments) == 1 and win.mark_in is None
    win.add_segment()  # senza marcatori: tutto il video
    assert [(s.start, s.end) for s in win.segments] == [(0, 49), (10, 24)]
    win.export()
    win._worker.wait()
    QApplication.processEvents()
    outs = [s.output for s in win.segments]
    assert all(o and o.exists() for o in outs)
    assert [probe(o).n_frames for o in outs] == [50, 15]
    assert not win.segments.pending()


@needs_ffmpeg
def test_marks_cross_clear_the_other(win, clip):
    _open(win, clip)
    win.player.seek(20)
    win.set_in()
    win.player.seek(5)
    win.set_out()
    assert win.mark_in is None and win.mark_out == 5


@needs_ffmpeg
def test_loop_playback_stays_in_range(win, clip):
    _open(win, clip)
    win.player.seek(10)
    win.set_in()
    win.player.seek(20)
    win.set_out()
    win.toggle_loop()
    assert win.player.loop == (10, 20)
    win.player.seek(0)
    win.player.play()
    assert win.player.index == 10
    win.player.pause()


@needs_ffmpeg
def test_edit_segment_restores_marks(win, clip):
    _open(win, clip)
    win.segments.add(5, 9)
    win.edit_segment(0)
    assert (win.mark_in, win.mark_out, win.player.index) == (5, 9, 5)
