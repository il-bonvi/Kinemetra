import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")
pytest.importorskip("pyqtgraph")

from conftest import needs_ffmpeg
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from test_analysis import _open, _wait, win  # noqa: F401  (win è una fixture)


@needs_ffmpeg
def test_il_lucchetto_ferma_le_modifiche_ma_non_lo_scorrimento(win, clip):  # noqa: F811
    _open(win, clip)
    lock = win.transport.lock
    assert not lock.isHidden() and not lock.isChecked()
    win.player.seek(5)
    win.set_in()
    win.player.seek(20)
    win.set_out()
    win.reps.mark()
    lock.click()
    assert win.reps.locked and lock.isChecked()
    win.player.seek(30)
    win.set_in()
    win.reps.mark()
    win.reps.toggle_key()
    win.player.seek(10)
    win.reps.remove()
    assert win.mark_in is None and len(win.reps.reps) == 1 and not win.reps.reps.keys
    assert not win.reps.bar.delete.isEnabled()

    line = win.timeline
    line.resize(600, 54)
    y, edge = 30, int(line._x(5))
    before = list(win.reps.reps)
    QTest.mousePress(line, Qt.MouseButton.LeftButton, pos=QPoint(edge, y))
    QTest.mouseMove(line, QPoint(edge + 100, y))
    QTest.mouseRelease(line, Qt.MouseButton.LeftButton, pos=QPoint(edge + 100, y))
    assert list(win.reps.reps) == before

    lock.click()
    win.player.seek(10)
    win.reps.remove()
    assert len(win.reps.reps) == 0


@needs_ffmpeg
def test_clic_e_trascinamento_sul_grafico_spostano_il_video(win, clip):  # noqa: F811
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.analyze()
    _wait(win)
    win.resize(1400, 900)
    win.show()
    for _ in range(10):
        QApplication.processEvents()
    graph = win.graph
    box = graph.getViewBox()

    def at(frame):
        x = box.mapViewToScene(QPointF(frame / graph._fps, 0)).x()
        return QPoint(graph.mapFromScene(x, 0).x(), graph.mapFromScene(box.sceneBoundingRect().center()).y())

    QTest.mousePress(graph.viewport(), Qt.MouseButton.LeftButton, pos=at(10))
    assert abs(win.player.index - 10) <= 1
    QTest.mouseMove(graph.viewport(), at(30))
    QTest.mouseRelease(graph.viewport(), Qt.MouseButton.LeftButton, pos=at(30))
    assert abs(win.player.index - 30) <= 1
