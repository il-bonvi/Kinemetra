import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")
pytest.importorskip("pyqtgraph")

from PySide6.QtWidgets import QApplication

from kinemetra.barbell import Detection
from kinemetra.ui.main_window import MainWindow

from conftest import needs_ffmpeg


class FakeBar:
    """Disco da 40 px che scende di 30 px in 1 s e risale; un secondo disco fermo."""

    name = "fake-bar"

    def __init__(self):
        self.i = 0

    def detect(self, frame):
        y = 40 + 30 * (1 - np.cos(2 * np.pi * self.i / 50)) / 2
        self.i += 1
        d = lambda cx, cy: Detection((cx - 20, cy - 20, cx + 20, cy + 20), 0.9, "plate")
        return [d(100, y), d(30, 90)]


def _wait(win):
    win._worker.wait()
    QApplication.processEvents()


@pytest.fixture
def win():
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.bar.backend = FakeBar()
    yield w
    w.player.close()
    app.processEvents()


@needs_ffmpeg
def test_detect_pick_scale_metrics_and_csv(win, clip):
    win.open_path(str(clip))
    _wait(win)
    bar = win.bar
    bar.start_pick()
    assert not win.view.picking and "rileva" in win.statusBar().currentMessage().lower()
    bar.detect()
    _wait(win)
    assert bar.detections is not None and len(bar.detections) == 50
    win.player.seek(0)
    bar.start_pick()
    assert win.view.picking and win.view.pick_mode == "bar"
    bar._on_click(104, 44)
    assert not win.view.picking and win.analysis._click is None   # il clic non e' dell'atleta
    # scala dal diametro (40 px = 450 mm): 30 px = 0,3375 m
    assert bar.metrics.range_m == pytest.approx(0.3375, abs=0.02)
    assert win.bar_panel.table.item(0, 1).text().endswith("cm")
    win.tabs.setCurrentWidget(win.bar_panel)
    assert not win.bar_graph.isHidden() and win.graph.isHidden()
    win.player.seek(25)
    assert win.view._bar is not None and win.view._bar[1] is not None
    # scala da due punti: 100 px = 1000 mm -> 30 px = 0,30 m
    bar.start_scale_pick()
    assert win.view.pick_mode == "scale"
    bar._on_click(5, 10)
    bar._on_click(5, 110)
    assert win.bar_panel.mode() == "points" and not win.view.picking
    assert bar.metrics.range_m == pytest.approx(0.30, abs=0.02)
    bar.export_csv()
    assert win.working.with_suffix(".bar.csv").is_file()
    # la cache dei rilevamenti si ricarica da sola
    win.open_path(str(win.working))
    _wait(win)
    assert bar.detections is not None and bar.traj is None


@needs_ffmpeg
def test_click_far_from_objects_keeps_picking(win, clip):
    win.open_path(str(clip))
    _wait(win)
    win.bar.detect()
    _wait(win)
    win.player.seek(0)
    win.bar.start_pick()
    win.bar._on_click(150, 5)
    assert win.view.picking and win.bar.traj is None
    win.cancel_pick()
    assert not win.view.picking


@needs_ffmpeg
def test_export_annotated_video_from_window(win, clip, tmp_path, monkeypatch):
    import cv2

    from kinemetra.ui import annotated_export as ae

    win.open_path(str(clip))
    _wait(win)
    win.statusBar().clearMessage()
    win.export_annotated()                       # senza analisi né traiettoria: niente da fare
    assert "Niente da disegnare" in win.statusBar().currentMessage()
    win.bar.detect()
    _wait(win)
    win.player.seek(0)
    win.bar.start_pick()
    win.bar._on_click(104, 44)
    out = tmp_path / "annotato.mp4"
    monkeypatch.setattr(ae.ExportDialog, "exec", lambda self: True)
    monkeypatch.setattr(ae.QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    win.export_annotated()
    _wait(win)
    cap = cv2.VideoCapture(str(out))
    assert cap.isOpened() and int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) == 50
    assert "Video salvato" in win.statusBar().currentMessage()


@needs_ffmpeg
def test_clear_and_hide_trajectory(win, clip):
    win.open_path(str(clip))
    _wait(win)
    bar = win.bar
    bar.detect()
    _wait(win)
    win.player.seek(0)
    bar.start_pick()
    bar._on_click(104, 44)
    assert bar.traj is not None and win.view._bar is not None
    win.bar_panel.show_overlay.setChecked(False)              # nascondi: i dati restano
    assert win.view._bar is None and bar.traj is not None and bar.metrics is not None
    win.bar_panel.show_overlay.setChecked(True)
    assert win.view._bar is not None
    bar.clear_trajectory()                                     # cancella: via anche i dati
    assert bar.traj is None and bar.metrics is None and win.view._bar is None
    assert bar.detections is not None                          # i rilevamenti restano
    assert win.bar_panel.table.item(0, 1).text() == "" and win.bar_graph.isHidden()
