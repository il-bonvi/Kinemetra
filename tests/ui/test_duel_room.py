import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")
pytest.importorskip("pyqtgraph")

from conftest import needs_ffmpeg
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from test_analysis import _open, _wait, win  # noqa: F401  (win è una fixture)

from kinemetra.pose.skeleton import INDEX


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
    assert b.rep == 0 and room.clock.n == 21
    chips = {c.text(): c for c in room.graphs.chips._chips}
    for name in ("knee", "hip"):
        chips[name].setChecked(True)
    QApplication.processEvents()
    assert set(room.graphs.plots) >= {"knee", "hip"}              # piu' angoli assieme
    assert a.view._angles == []                                   # goniometri: solo se richiesti
    room.gonio_chip.setChecked(True)
    assert len(a.view._angles) == len(room.graphs.visible_keys()) and len(b.view._angles) > 0
    room.gonio_chip.setChecked(False)
    assert "%" in room.time.text() and " s" in room.time.text()
    plot = room.graphs.plots["knee"]
    plot.setXRange(10, 20)
    plot.recenter_btn.click()
    assert plot.viewRange()[0][0] <= 0 and plot.viewRange()[0][1] >= 99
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
    room.side_chip.setChecked(True)
    QApplication.processEvents()
    bone = "l_knee|l_ankle"                                        # togli e rimetti, come nel video normale
    a.view.element_clicked.emit("bone", bone, room.mapToGlobal(room.rect().center()))
    room.skeleton.menu.actions()[0].trigger()
    assert a.view.style.hidden_bones == (bone,) == b.view.style.hidden_bones       # stesso video: vale per i due
    assert win.appearance.style().hidden_bones == (bone,)         # anche l'editor lo vede
    assert win.working.with_suffix(".look.json").is_file()
    room.skeleton_btn.click()
    actions = {x.text(): x for x in room.skeleton.menu.actions()}
    actions["Gambe"].setChecked(False)
    assert "legs" not in a.view.style.parts and not win.appearance.parts["legs"].isChecked()
    room.skeleton_btn.click()
    {x.text(): x for x in room.skeleton.menu.actions()}["Rimostra tutto"].trigger()
    assert a.view.style.hidden_bones == () and "legs" in a.view.style.parts
    assert win.appearance.parts["legs"].isChecked()
    room.over_chip.setChecked(True)                               # clic sugli scheletri sovrapposti
    QApplication.processEvents()
    room.clock.seek(0)
    pose = room.canvas.poses[0]
    mid = (pose.xy[INDEX["l_knee"]] + pose.xy[INDEX["l_ankle"]]) / 2
    QTest.mouseClick(room.canvas, Qt.MouseButton.LeftButton, pos=room.canvas.map(*mid).toPoint())
    assert [x.text().split("Nascondi ")[0] for x in room.skeleton.menu.actions()][0] in ("", "A · ")
    room.skeleton.menu.close()
    a.change.click()
    assert a.lift() is None
    win.duel.close_videos()
