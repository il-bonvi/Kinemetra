import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")
pytest.importorskip("pyqtgraph")

from PySide6.QtWidgets import QApplication

from kinemetra.ui.compare_window import CompareWindow
from kinemetra.ui.main_window import MainWindow

from conftest import needs_ffmpeg
from test_analysis import FakeBackend, FakeDetector


def _wait(w):
    w._worker.wait()
    QApplication.processEvents()


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@needs_ffmpeg
def test_compare_two_lifts_end_to_end(app, clip, tmp_path):
    main = MainWindow()
    main.analysis.detector, main.analysis.backend = FakeDetector(), FakeBackend()
    try:
        main.open_path(str(clip))
        _wait(main)
        main.open_compare()  # senza analisi: non apre nulla
        assert getattr(main, "_compare", None) is None
        an = main.analysis
        an.start_pick()
        _wait(main)
        an._on_click(80, 60)
        an.panel.static.setChecked(False)  # la posa finta segue il riquadro
        an.analyze()
        _wait(main)
        main.player.seek(5)
        main.set_in()
        main.player.seek(45)
        main.set_out()
        main.open_compare()
        win = main._compare
        a = win.pa.lift
        assert (a.start, a.end) == (5, 45) and a.label == "lift"
        # B: lo stesso video (stesso atleta, altra "alzata") caricato dal file
        win.load_video(win.pb, str(clip))
        _wait(win)
        b = win.pb.lift
        assert b is not None and (b.start, b.end) == (0, 49)
        # modo "per punti chiave" senza punti chiave = come lineare; numero diverso -> messaggio
        win.pa.player.seek(25)
        win.pa.add_key()
        assert a.keys == [25] and "punti chiave" in win.status.text()
        win.auto_angle.setCurrentText("knee")
        win.auto_keys()  # il fondo del ginocchio e' a meta' alzata
        assert len(a.keys) == 1 and len(b.keys) == 1 and win.aligned is not None
        assert win.status.text() == ""
        assert abs(a.keys[0] - 25) <= 2 and abs(b.keys[0] - 25) <= 2
        win.mode.setCurrentIndex(2)  # tempo reale
        win.quantity.setCurrentIndex(1)  # velocita' angolare
        assert win.aligned.mode == "real" and win.table.rowCount() > 5
        win.export_csv()
        assert list(tmp_path.glob("*.compare.csv")) or list(clip.parent.glob("*.compare.csv"))
        # il tasto I del pannello attivo cambia solo quella alzata
        win._activate(win.pb)
        win.pb.player.seek(10)
        win.pb.set_in()
        assert b.start == 10 and a.start == 5 and not b.keys[0] < 10
        win.close()
    finally:
        main.player.close()
        main.close()


def test_pane_rules_and_active_switch(app):
    from kinemetra.compare import Lift
    win = CompareWindow({"preset": "squat", "side": None, "internal": True, "cutoff": 6.0, "filter_on": True})
    try:
        v = np.linspace(0, 1, 30)
        lift = Lift("x", 25.0, {"knee": v}, {"knee": np.zeros(30, bool)}, 0, 29)
        win.pa.lift = lift  # senza video: solo regole sui punti chiave
        win.pa.player.index = 0
        win.pa.add_key()  # frame 0 = inizio: rifiutato
        assert lift.keys == []
        win._activate(win.pb)
        assert win.active is win.pb
    finally:
        win.close()
