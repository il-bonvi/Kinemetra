import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")
pytest.importorskip("pyqtgraph")

from PySide6.QtWidgets import QApplication

from kinemetra import workflow as wf
from kinemetra.pose.skeleton import INDEX, N_POINTS, add_derived
from kinemetra.ui.main_window import MainWindow

from conftest import needs_ffmpeg


class FakeDetector:
    def detect(self, frame):
        return np.array([[10, 5, 150, 115]], dtype=float)


class FakeBackend:
    """Squat sintetico a 160x120: il ginocchio avanza e rientra; lato destro vicino."""

    name = "fake"

    def __init__(self):
        self.i = 0

    def estimate(self, frame, box):
        d = 25 * (1 - np.cos(2 * np.pi * self.i / 50)) / 2
        self.i += 1
        pts = np.zeros((N_POINTS, 3), dtype=np.float32)
        for s, conf in (("l", 0.4), ("r", 0.9)):
            pts[INDEX[f"{s}_hip"], :2] = (80, 30 + d)
            pts[INDEX[f"{s}_knee"], :2] = (80 + d, 60)
            pts[INDEX[f"{s}_ankle"], :2] = (75, 100)
            pts[INDEX[f"{s}_shoulder"], :2] = (80, 10 + d)
            pts[INDEX[f"{s}_heel"], :2] = (70, 105)
            pts[INDEX[f"{s}_toe"], :2] = (95, 105)
            for n in ("hip", "knee", "ankle", "shoulder", "heel", "toe"):
                pts[INDEX[f"{s}_{n}"], 2] = conf
        pts[INDEX["nose"]] = (82, 5, 0.9)
        return add_derived(pts)


def _wait(win):
    win._worker.wait()
    QApplication.processEvents()


@pytest.fixture
def win():
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.analysis.detector, w.analysis.backend = FakeDetector(), FakeBackend()
    yield w
    w.player.close()
    app.processEvents()


def _open(win, path):
    win.open_path(str(path))
    _wait(win)


@needs_ffmpeg
def test_pick_analyze_and_reload(win, clip):
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    assert win.view.picking
    an._on_click(80, 60)
    assert not win.view.picking and an._click == (80, 60)
    an.analyze()
    _wait(win)
    assert an.result is not None and set(an.result.values) >= {"knee", "hip", "trunk"}
    assert not win.graph.isHidden() and win.analysis_panel.table.rowCount() == len(an.result.values)
    assert wf.has_analysis(win.working)
    win.player.seek(25)
    assert win.analysis_panel.table.item(0, 1).text().endswith("°")
    assert win.view._skeleton is not None
    # angoli: opzioni del pannello ricalcolano subito
    win.analysis_panel.preset.setCurrentText("deadlift")
    assert "knee" in an.result.values
    win.analysis_panel.internal.setChecked(True)
    assert an.result.internal
    # ripartenza: l'analisi accanto al video si carica da sola
    w2 = MainWindow()
    try:
        w2.open_path(str(win.working))
        _wait(w2)
        assert w2.analysis.result is not None
    finally:
        w2.player.close()


@needs_ffmpeg
def test_analyze_without_athlete_asks_to_pick(win, clip):
    _open(win, clip)
    win.analysis.analyze()
    assert win._worker is None
    assert "scegli" in win.statusBar().currentMessage().lower()


@needs_ffmpeg
def test_csv_export(win, clip):
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.analyze()
    _wait(win)
    an.export_csv()
    csv = win.working.with_suffix(".angles.csv")
    assert csv.is_file() and csv.read_text().splitlines()[0].startswith("frame,time_s,knee")
