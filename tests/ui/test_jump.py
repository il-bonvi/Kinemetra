import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")
pytest.importorskip("pyqtgraph")

from conftest import needs_ffmpeg
from test_rep_bar import _mark, _open
from PySide6.QtWidgets import QApplication


@needs_ffmpeg
def test_il_clic_sulla_barra_non_ferma_la_riproduzione(clip):
    QApplication.instance() or QApplication([])
    w = _open(clip)                       # 50 frame a 25 fps
    _mark(w, 5, 20)
    _mark(w, 30, 45)
    w.player.seek(2)
    w.player.play()
    w.timeline.seek_requested.emit(25)
    assert w.player.playing and w.player.index == 25
    w.graph.seek_requested.emit(10)
    assert w.player.playing and w.player.index == 10
    w.player.pause()
    w.reps.go(0)
    w.reps.toggle_loop()                  # parte e ripete la rep 1
    w.timeline.seek_requested.emit(35)    # nella rep 2: ora si ripete quella
    assert w.player.playing and w.player.loop == (30, 45)
    w.timeline.seek_requested.emit(48)    # fuori da ogni rep: nessun ciclo
    assert w.player.playing and w.player.loop is None
    w.player.pause()
    w.timeline.seek_requested.emit(12)    # da fermo resta fermo
    assert not w.player.playing and w.player.index == 12
    w.player.close()


def test_barra_delle_rep_su_una_riga_se_c_e_posto():
    from kinemetra.ui.rep_bar import RepBar

    QApplication.instance() or QApplication([])
    bar = RepBar()
    bar.set_state(3, None, None)
    bar.show()
    bar.resize(1800, 60)
    QApplication.processEvents()
    assert bar.delete.text() == "Elimina rep  [Maiusc+Canc]"
    bar.resize(bar.minimumSizeHint().width(), 60)
    QApplication.processEvents()
    assert bar.delete.text() == "Elimina rep\n[Maiusc+Canc]"
    bar.resize(1800, 60)
    QApplication.processEvents()
    assert bar.delete.text() == "Elimina rep  [Maiusc+Canc]"
