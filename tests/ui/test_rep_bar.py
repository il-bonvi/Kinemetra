import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")
pytest.importorskip("pyqtgraph")

from PySide6.QtWidgets import QApplication

from kinemetra.ui.main_window import MainWindow

from conftest import needs_ffmpeg


def _open(path):
    w = MainWindow()
    w.open_path(str(path))
    w._worker.wait()
    QApplication.processEvents()
    return w


def _mark(w, a, b):
    w.player.seek(a)
    w.set_in()
    w.player.seek(b)
    w.reps.mark()                       # senza O: la fine e' il frame corrente


@needs_ffmpeg
def test_segna_salta_ripeti_elimina_e_ricarica(clip):
    QApplication.instance() or QApplication([])
    w = _open(clip)                       # 50 frame a 25 fps
    _mark(w, 5, 20)
    _mark(w, 30, 45)
    bar = w.editor.findChild(type(w.reps.bar))
    assert len(w.reps.reps) == 2 and len(bar.chips) == 2 and w.mark_in is None
    assert "Rep 2 di 2" in bar.title.text()
    w.reps.step(-1)
    assert w.player.index == 5 and w.reps.current == 0 and bar.chips[0].isChecked()
    w.reps.toggle_loop()
    assert w.player.loop == (5, 20)
    bar.chips[1].click()
    assert w.player.index == 30 and w.player.loop == (30, 45)
    w.player.seek(25)                                   # fuori da ogni rep: nessun ciclo
    assert w.reps.current is None and w.player.loop is None and "fuori rep" in bar.title.text()
    w.toggle_loop()                                     # L spegne il ciclo della rep
    assert not w.reps.looping
    w.reps.go(0)
    w.reps.remove()
    assert len(w.reps.reps) == 1 and (w.mark_in, w.mark_out) == (5, 20)
    video = w.working
    w.close()
    again = _open(video)
    assert [(r.start, r.end) for r in again.reps.reps] == [(30, 45)]
    again.close()


@needs_ffmpeg
def test_modifica_bordi_grafico_e_segni_alla_riapertura(clip):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    from kinemetra.corrections.store import Corrections

    QApplication.instance() or QApplication([])
    w = _open(clip)
    w.resize(1100, 700)
    w.show()
    _mark(w, 5, 20)
    _mark(w, 30, 45)
    assert len(w.graph._rep_items) == 6
    w.player.seek(25)
    w.reps.edge_here("end")                             # fuori rep: la fine va alla precedente
    assert w.reps.reps[0].end == 25
    w.player.seek(27)
    w.reps.edge_here("start")                           # e l'inizio alla successiva
    assert w.reps.reps[1].start == 27
    tl = w.timeline
    y = int(tl._track().center().y())
    QTest.mousePress(tl, Qt.MouseButton.LeftButton, pos=QPoint(int(tl._x(46)), y))
    QTest.mouseMove(tl, QPoint(int(tl._x(40.5)), y))
    tl.mouseMoveEvent(_drag_event(tl._x(40.5), y))
    QTest.mouseRelease(tl, Qt.MouseButton.LeftButton, pos=QPoint(int(tl._x(40.5)), y))
    assert 38 <= w.reps.reps[1].end <= 41
    w.close()


def _drag_event(x, y):
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent

    pos = QPointF(x, y)
    return QMouseEvent(QEvent.Type.MouseMove, pos, pos, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton,
                       Qt.KeyboardModifier.NoModifier)


def test_grafico_pulsanti_fuori_dalle_curve_e_scala_aderente():
    import numpy as np

    from kinemetra.ui.graph import AngleGraph

    app = QApplication.instance() or QApplication([])
    g = AngleGraph()
    g.resize(900, 190)
    g.show()
    v = np.linspace(40, 180, 300)
    g.set_data({"knee": v}, {"knee": np.zeros(300, bool)}, 30, {"knee"})
    g.set_reps([(10, 100)])
    for _ in range(3):
        app.processEvents()
    vb = g.getViewBox()
    top = g.mapFromScene(vb.sceneBoundingRect().topLeft()).y()
    assert top >= g.curve_legend.geometry().bottom()      # i pulsanti stanno sopra, non sulle curve
    low, high = vb.viewRange()[1]
    assert 30 < low < 40 and 180 < high < 215             # poco margine sotto, spazio per i numeri sopra
    g.close()
