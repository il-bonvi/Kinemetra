"""Barra di taglio (trascinamento) e «tieni solo i tagli»."""

import os
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from kinemetra.catalog import Catalog, keep_cuts
from kinemetra.ui.cut_bar import CutBar
from kinemetra.ui.segments import SegmentList

from conftest import needs_ffmpeg


@pytest.fixture
def bar():
    QApplication.instance() or QApplication([])
    b = CutBar(SegmentList())
    b.resize(1032, b.height())  # 1000 px di striscia = 10 px per frame
    b.set_video(None, 25.0, 100)
    b.show()
    yield b
    b.close()


def drag(bar, a, b, y=50, mods=Qt.KeyboardModifier.ShiftModifier):
    QTest.mousePress(bar, Qt.MouseButton.LeftButton, mods, QPoint(a, y))
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent

    move = QMouseEvent(QEvent.Type.MouseMove, QPointF(b, y), QPointF(b, y), Qt.MouseButton.NoButton,
                       Qt.MouseButton.LeftButton, mods)
    QApplication.sendEvent(bar, move)
    QTest.mouseRelease(bar, Qt.MouseButton.LeftButton, pos=QPoint(b, y))


def spans(bar):
    return [(s.start, s.end) for s in bar.segments]


def x(bar, frame):
    return round(bar.x_of(frame))


def test_drag_creates_multiple_cuts_and_handles_resize(bar):
    drag(bar, x(bar, 10), x(bar, 30))
    drag(bar, x(bar, 60), x(bar, 80))
    assert spans(bar) == [(10, 29), (60, 79)]
    drag(bar, x(bar, 10) - 7, x(bar, 5) - 7)     # maniglia di inizio
    drag(bar, x(bar, 30) + 7, x(bar, 90))        # la fine si ferma contro il taglio dopo
    assert spans(bar) == [(5, 59), (60, 79)]


def test_move_is_clamped_and_click_does_not_create(bar):
    drag(bar, x(bar, 10), x(bar, 30))
    drag(bar, x(bar, 20), x(bar, 200))
    assert spans(bar) == [(80, 99)]
    QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=QPoint(x(bar, 40), 50))
    drag(bar, x(bar, 40), x(bar, 60), y=5)       # sul righello si scorre soltanto
    assert spans(bar) == [(80, 99)]


def test_plain_drag_only_scrubs(bar):
    seen = []
    bar.seek_requested.connect(seen.append)
    none = Qt.KeyboardModifier.NoModifier
    drag(bar, x(bar, 10), x(bar, 30), mods=none)         # punto libero: nessun taglio
    assert spans(bar) == [] and seen[-1] == 30
    drag(bar, x(bar, 40), x(bar, 60))
    drag(bar, x(bar, 50), x(bar, 70), mods=none)         # dentro un taglio: non si sposta
    assert spans(bar) == [(40, 59)] and seen[-1] == 70


def test_changing_an_exported_cut_marks_it_to_save_again(tmp_path):
    s = SegmentList()
    s.add(0, 9)
    s[0].output = tmp_path / "a.mp4"
    s.set(0, 0, 12)
    assert s.pending() and s.discarded == {tmp_path / "a.mp4"}


def _catalog(tmp_path):
    src = tmp_path / "v.mp4"
    src.write_bytes(b"originale")
    cat = Catalog(tmp_path / "cat")
    cat.root.mkdir()
    entry = cat.add(src, "Ada", None, "squat", 100)
    clips = [entry.folder / f"v_t{n:02d}.kinemetra.mp4" for n in (1, 2)]
    for c in clips:
        c.write_bytes(b"clip")
    (entry.folder / "v_t01.kinemetra.reps.json").write_text("{}")
    return cat, entry, clips


def test_keep_only_moves_clips_then_trashes_the_source(tmp_path):
    cat, entry, clips = _catalog(tmp_path)
    made, trashed = keep_cuts.keep_only(cat, entry, clips, lambda f: shutil.rmtree(f) or True)
    assert trashed and not entry.folder.exists()
    assert [m.video_path.read_bytes() for m in made] == [b"clip", b"clip"]
    assert all((m.athlete, m.lift, m.load_kg) == ("Ada", "squat", 100) for m in made)
    assert (made[0].folder / "v_t01.kinemetra.reps.json").is_file()


def test_keep_only_rolls_back_if_a_move_fails(tmp_path, monkeypatch):
    cat, entry, clips = _catalog(tmp_path)
    add, calls, trashed = cat.add, [], []

    def failing(*a, **k):
        calls.append(1)
        if len(calls) == 2:
            raise OSError("disco pieno")
        return add(*a, **k)

    monkeypatch.setattr(cat, "add", failing)
    with pytest.raises(OSError):
        keep_cuts.keep_only(cat, entry, clips, trashed.append)
    assert not trashed and all(c.is_file() for c in clips)
    assert (entry.folder / "v_t01.kinemetra.reps.json").is_file() and len(cat.entries()) == 1


@needs_ffmpeg
def test_keys_set_the_cuts(clip):
    from kinemetra.ui.main_window import MainWindow

    QApplication.instance() or QApplication([])
    win = MainWindow()
    win.open_path(str(clip))
    win._worker.wait()
    QApplication.processEvents()
    at = win.player.seek
    at(5)
    win.cuts.new_here()                  # X: apre i Tagli e taglia da qui
    assert win.cuts.active
    at(20)
    win.set_out()                        # dentro il taglio: la fine viene qui
    at(30)
    win.set_in()
    at(40)
    win.set_out()
    at(10)
    win.set_in()                         # taglio sotto il cursore, anche se ne e' scelto un altro
    assert [(s.start, s.end) for s in win.segments] == [(10, 20), (30, 40)]
    at(25)
    win.set_out()                        # tra due tagli: allunga il precedente
    assert (win.segments[0].end, win.segments[1].start) == (25, 30)
    win.cuts.step(1)
    assert win.player.index == 30
    win.cuts.go_edge("end")
    assert win.player.index == 40
    win.player.close()
    win.cut_bar.release()


def test_cut_panel_does_not_stretch_the_window():
    """Il pannello scorre: non deve spingere la barra di taglio sotto il bordo dello schermo."""
    from kinemetra.ui.main_window import MainWindow

    QApplication.instance() or QApplication([])
    win = MainWindow()
    win.resize(1280, 720)
    win.show()
    win.show_panel(win.panel)
    QApplication.processEvents()
    assert win.minimumSizeHint().height() <= 720
    win.resize(1920, 1000)
    for _ in range(40):
        QApplication.processEvents()
        QTest.qWait(10)
    keep = win.panel._keep
    assert keep.mapTo(win, keep.rect().bottomLeft()).y() < win.height()  # «Tieni solo i tagli» in vista
    win.close()
