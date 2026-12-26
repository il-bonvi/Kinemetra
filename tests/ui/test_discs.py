import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")
pytest.importorskip("pyqtgraph")

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from kinemetra.barbell.annotations import load_annotations
from kinemetra.ui.main_window import MainWindow

from conftest import needs_ffmpeg

LEFT = Qt.MouseButton.LeftButton


@pytest.fixture
def win(clip):
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.resize(1400, 900)
    w.show()
    w.open_path(str(clip))
    w._worker and w._worker.wait()
    app.processEvents()
    w.reps.reps.add(0, 49)                 # si disegna solo dentro le rep
    w.reps._show(w.reps.reps.at(0))
    yield w
    w.player.close()
    w.close()
    app.processEvents()


def _at(win, x, y):
    q = win.view._to_widget(x, y, win.view._rects()[0])
    return QPoint(round(q.x()), round(q.y()))


def _drag(win, a, b):
    QTest.mousePress(win.view, LEFT, Qt.KeyboardModifier.NoModifier, _at(win, *a))
    QTest.mouseMove(win.view, _at(win, *b))
    QTest.mouseRelease(win.view, LEFT, Qt.KeyboardModifier.NoModifier, _at(win, *b))


def _key(win, key, mod=Qt.KeyboardModifier.NoModifier):
    QTest.keyClick(win, key, mod)
    QApplication.processEvents()


@needs_ffmpeg
def test_draw_move_confirm_and_metrics(win, clip):
    win.activateWindow()
    QTest.qWaitForWindowActive(win)
    _key(win, Qt.Key.Key_T)
    assert win.discs.active and win.current_panel() is win.bar_panel
    win.player.seek(0)
    QApplication.processEvents()
    _drag(win, (60, 40), (80, 40))
    (d,) = win.discs.ann.frames[0]
    assert d.follow and d.cx == pytest.approx(60, abs=1) and d.a == pytest.approx(20, abs=1)
    _key(win, Qt.Key.Key_Return)                      # conferma e avanza, non aggiunge un taglio
    assert win.discs._index == 10
    _drag(win, (60, 40), (60, 70))                    # sposta la proposta
    (m,) = win.discs.ann.frames[10]
    assert m.cy == pytest.approx(70, abs=1) and m.a == pytest.approx(d.a)
    _key(win, Qt.Key.Key_Right, Qt.KeyboardModifier.AltModifier)
    assert win.discs.ann.frames[10][0].cx == pytest.approx(m.cx + 1)
    assert win.bar.traj.label == "disegnato" and win.bar.traj.valid.sum() == 11
    assert win.bar.metrics is not None
    _key(win, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert win.discs.ann.frames[10][0].cx == pytest.approx(m.cx)
    assert load_annotations(win.working).frames == win.discs.ann.frames
    win.toggle_tool(1)                                # cambiando scheda l'editor si spegne
    assert not win.discs.active


@needs_ffmpeg
def test_second_disc_follow_and_delete(win):
    win.show_panel(win.bar_panel)
    win.discs.set_active(True)
    _drag(win, (40, 40), (55, 40))
    _drag(win, (100, 70), (112, 70))
    assert [d.follow for d in win.discs.ann.frames[0]] == [True, False]
    win.discs.editor.follow_selected()
    assert [d.follow for d in win.discs.ann.frames[0]] == [False, True]
    win.discs.editor.delete_selected()
    assert len(win.discs.ann.frames[0]) == 1 and win.bar.traj is None


@needs_ffmpeg
def test_five_rim_clicks_refine_the_disc_without_duplicating_it(win):
    win.show_panel(win.bar_panel)
    win.discs.set_active(True)
    _drag(win, (80, 60), (110, 60))
    shift = Qt.KeyboardModifier.ShiftModifier
    points = [(108, 60), (80, 84), (52, 60), (80, 36), (99.8, 77)]
    QTest.mouseClick(win.view, LEFT, shift, _at(win, 1, 1))
    win.discs.undo()                                  # toglie il punto, non il disco
    assert not win.discs.editor.rim and len(win.discs.ann.frames[0]) == 1
    for p in points:
        QTest.mouseClick(win.view, LEFT, shift, _at(win, *p))
    (d,) = win.discs.ann.frames[0]
    assert d.follow and (d.cx, d.cy) == pytest.approx((80, 60), abs=1.5)
    assert (d.a, d.b) == pytest.approx((28, 24), abs=1.5)


@needs_ffmpeg
def test_five_point_mode_and_two_confirm_steps(win):
    win.activateWindow()
    QTest.qWaitForWindowActive(win)
    _key(win, Qt.Key.Key_T)
    _key(win, Qt.Key.Key_5)
    assert win.bar_panel.discs.five.isChecked() and win.view.discs.five
    for p in [(108, 60), (80, 84), (52, 60), (80, 36), (99.8, 77)]:
        QTest.mouseClick(win.view, LEFT, Qt.KeyboardModifier.NoModifier, _at(win, *p))
    (d,) = win.discs.ann.frames[0]
    assert (d.cx, d.cy) == pytest.approx((80, 60), abs=1.5)
    _key(win, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
    assert win.discs._index == 1
    _key(win, Qt.Key.Key_Return)
    assert win.discs._index == 11 and sorted(win.discs.ann.frames) == [0, 1]


@needs_ffmpeg
def test_bar_graph_moves_between_panel_and_video(win):
    win.show_panel(win.bar_panel)
    win.discs.set_active(True)
    _drag(win, (60, 40), (80, 40))
    win.discs.confirm()
    win.discs.confirm()
    win._place_bar_graph(False)
    assert win.bar_panel.isAncestorOf(win.bar_graph) and not win.bar_graph.isHidden()
    win.bar_panel.move_graph.click()
    assert win.bar_below and not win.bar_panel.isAncestorOf(win.bar_graph) and not win.bar_graph.isHidden()
    win.toggle_tool(1)
    assert win.bar_graph.isHidden()                   # sotto il video solo con la scheda Bilanciere
    win._place_bar_graph(False)


@needs_ffmpeg
def test_hide_proposal_and_cross_cursor_after_pan(win):
    win.activateWindow()
    QTest.qWaitForWindowActive(win)
    _key(win, Qt.Key.Key_T)
    _drag(win, (60, 40), (80, 40))
    _key(win, Qt.Key.Key_Return)
    assert len(win.view.discs.discs) == 1             # proposta del frame di prima
    _key(win, Qt.Key.Key_X)
    assert not win.view.discs.discs and "nascosta" in win.bar_panel.discs.status.text()
    _key(win, Qt.Key.Key_Return)                      # niente di invisibile viene salvato
    assert sorted(win.discs.ann.frames) == [0]
    win.view.zoom_by(3)
    QTest.mousePress(win.view, Qt.MouseButton.RightButton, pos=win.view.rect().center())
    QTest.mouseRelease(win.view, Qt.MouseButton.RightButton, pos=win.view.rect().center())
    assert win.view.cursor().shape() == Qt.CursorShape.CrossCursor


@needs_ffmpeg
def test_drawing_and_results_live_inside_reps(win, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    win.reps.reps.remove(0)
    win.reps.reps.add(0, 14)
    win.reps.reps.add(30, 49)
    win.show_panel(win.bar_panel)
    win.discs.set_active(True)
    for start, end in ((0, 14), (30, 49)):
        win.player.seek(start)
        QApplication.processEvents()
        _drag(win, (60, 40), (80, 40))
        win.discs.confirm()                           # +10, dentro la rep
        assert win.discs._index == start + 10
        win.discs.confirm()                           # il passo si ferma sull'ultimo frame della rep
        assert win.discs._index == end
        win.discs.confirm()
    assert win.discs._index == 49                     # ultima rep finita: non esce
    full = win.bar.full.valid
    assert full[:15].all() and full[30:].all() and not full[15:30].any()
    assert win.bar.traj.valid.sum() == 20 and win.bar.rep == 2
    win.player.seek(20)
    QApplication.processEvents()
    _drag(win, (60, 40), (80, 40))                    # fuori dalle rep non si disegna
    assert 20 not in win.discs.ann.frames and win.bar.traj is None
    win.player.seek(35)
    QApplication.processEvents()
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.No)
    win.discs.clear_rep()
    assert len(win.discs.ann.marked((30, 49))) == 3
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    win.discs.clear_rep()
    assert win.discs.ann.marked() == [0, 10, 14] and win.bar.traj is None
    win.discs.undo()
    assert len(win.discs.ann.marked((30, 49))) == 3


@needs_ffmpeg
def test_follow_button_fills_the_rep_and_one_undo_removes_it(win, monkeypatch):
    from dataclasses import replace

    from kinemetra.ui import disc_controller

    def fake(read, start, end, disc, keep):
        assert read(start) is not None
        for i in range(start + 1, 21):               # poi "incerto"
            yield i, replace(disc, cx=disc.cx + i, auto=True)

    monkeypatch.setattr(disc_controller, "follow_disc", fake)
    win.activateWindow()
    QTest.qWaitForWindowActive(win)
    _key(win, Qt.Key.Key_T)
    _key(win, Qt.Key.Key_Q)                           # senza disco: non fa niente
    assert not win.discs.ann.frames
    _drag(win, (60, 40), (80, 40))
    _key(win, Qt.Key.Key_Q)
    assert win.discs.ann.marked() == list(range(21))
    QTest.qWait(300)                                  # il salto al frame incerto
    assert win.discs._index == 21
    win.player.seek(5)
    QApplication.processEvents()
    assert win.view.discs.discs[0].auto and "automatico" in win.bar_panel.discs.status.text()
    win.discs.confirm(1)                              # controllato
    assert not win.discs.ann.frames[5][0].auto
    win.discs.undo()
    win.discs.undo()
    assert win.discs.ann.marked() == [0]


@needs_ffmpeg
def test_dataset_export_from_the_window(win, tmp_path, monkeypatch):
    from kinemetra.ui import disc_export

    said = []
    monkeypatch.setattr(disc_export.catalog_flow, "saved", lambda: None)
    monkeypatch.setattr(disc_export.QFileDialog, "getExistingDirectory", lambda *a: str(tmp_path / "ds"))
    monkeypatch.setattr(disc_export.QMessageBox, "information", lambda _w, _t, text: said.append(text))
    win.show_panel(win.bar_panel)
    win.discs.set_active(True)
    _drag(win, (60, 40), (80, 40))
    disc_export.export_disc_dataset(win)
    assert said and "1 frame e 1 dischi" in said[0]
    assert len(list((tmp_path / "ds" / "dischi").rglob("*.jpg"))) == 1


@needs_ffmpeg
def test_timeline_marks_frames_with_discs(win):
    win.discs.set_active(True)
    win.player.seek(0)
    QApplication.processEvents()
    _drag(win, (60, 40), (80, 40))
    assert win.timeline._discs == [0] and win.timeline._discs_auto == []
    win.discs.confirm(10)
    QApplication.processEvents()
    win.discs.confirm(10)
    assert win.timeline._discs == [0, 10]
    win.discs.undo()
    assert win.timeline._discs == [0]


@needs_ffmpeg
def test_press_and_drag_on_bar_graph_moves_video(win):
    win.discs.set_active(True)
    for frame in (0, 40):
        win.player.seek(frame)
        QApplication.processEvents()
        _drag(win, (60, 80 - frame), (80, 80 - frame))
    win.show_panel(win.bar_panel)
    QTest.qWait(400)
    g = win.bar_graph
    assert g.isVisible()

    def at(frame):
        return g.mapFromScene(g.p_v.vb.mapViewToScene(QPointF(frame / win.player.fps, 0)))

    QTest.mousePress(g.viewport(), LEFT, Qt.KeyboardModifier.NoModifier, at(10))
    assert win.discs._index == 10
    for frame in (20, 30):
        move = QMouseEvent(QEvent.Type.MouseMove, QPointF(at(frame)), QPointF(g.viewport().mapToGlobal(at(frame))),
                           Qt.MouseButton.NoButton, LEFT, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(g.viewport(), move)
        QApplication.processEvents()
        assert win.discs._index == frame
        assert g._cursors[0].value() == pytest.approx(frame / win.player.fps)
    QTest.mouseRelease(g.viewport(), LEFT, Qt.KeyboardModifier.NoModifier, at(30))
