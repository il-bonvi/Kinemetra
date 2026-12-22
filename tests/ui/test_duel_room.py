import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")
pytest.importorskip("pyqtgraph")

from conftest import needs_ffmpeg
from PySide6.QtWidgets import QApplication
from test_analysis import _open, _wait, win  # noqa: F401  (win è una fixture)


def _load_done(room):
    while room.loader.busy:
        room.loader.wait()
        QApplication.processEvents()


@needs_ffmpeg
def test_dal_video_alla_stanza_affiancati_e_sovrapposti(win, clip):  # noqa: F811
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.analyze()
    _wait(win)
    for a, b in ((2, 20), (25, 45)):
        win.player.seek(a)
        win.set_in()
        win.player.seek(b)
        win.reps.mark()
    win.show()
    win.resize(1200, 800)
    win.player.seek(30)
    win.show_duel()
    room = win.duel
    _load_done(room)
    a, b = room.slots
    assert win.stack.currentWidget() is room and a.rep == 1 and (a.lift().start, a.lift().end) == (25, 45)
    assert [c.text() for c in a.chips] == ["Video intero", "Rep 1", "Rep 2"]
    assert b.lift() is None and room.clock.n == 21
    room.load(b, str(win.working))
    _load_done(room)
    assert b.rep == 0 and room.clock.n == 21 and room.angle.count() > 0
    room.clock.seek(room.clock.n - 1)
    assert room.current_frames() == [45, 20]                      # fine con fine
    room.over_chip.setChecked(True)
    QApplication.processEvents()
    assert room.canvas.isVisible() and not a.pages.isVisible() and len(room.canvas.poses) == 2
    assert not room.canvas.grab().isNull()
    room.real_chip.setChecked(True)
    assert room.clock.n == 21 and room.current_frames() == [45, 20]
    room.clock.seek(0)
    room.clock.play()
    assert room.clock.playing
    win.go_home()
    assert not room.clock.playing and win.stack.currentWidget() is win.library
    win.show_duel()                                               # ritorno: scelte e rep restano
    _load_done(room)
    assert a.rep == 1 and b.rep == 0
    a.change.click()
    assert a.lift() is None
    win.duel.close_videos()
