import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")
pytest.importorskip("pyqtgraph")

from PySide6.QtWidgets import QApplication

from kinemetra.barbell.shapes import circle
from kinemetra.ui.main_window import MainWindow

from conftest import needs_ffmpeg


def _wait(win):
    win._worker and win._worker.wait()
    QApplication.processEvents()


@pytest.fixture
def win():
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    yield w
    w.player.close()
    app.processEvents()


def _draw_lift(win, clip):
    """Disco da 40 px che scende di 30 px in 1 s e risale, disegnato ogni 5 frame."""
    win.open_path(str(clip))
    _wait(win)
    if not len(win.reps.reps):
        win.reps.reps.add(0, 49)
        win.reps._save()
        win.reps._show(win.reps.reps.at(0))
    win.show_panel(win.bar_panel)
    win.discs.set_active(True)
    for i in [*range(0, 50, 5), 49]:
        win.player.seek(i)
        QApplication.processEvents()
        y = 40 + 30 * (1 - np.cos(2 * np.pi * i / 50)) / 2
        win.discs.editor.add(circle(100, y, 20))
    win.discs.set_active(False)
    win.player.seek(0)


@needs_ffmpeg
def test_scale_metrics_and_csv(win, clip):
    _draw_lift(win, clip)
    bar = win.bar
    # scala dal diametro (40 px = 450 mm): 30 px = 0,3375 m
    assert bar.metrics.range_m == pytest.approx(0.3375, abs=0.02)
    assert win.bar_panel.table.item(0, 1).text().endswith("cm")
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
    assert win.working.with_suffix(".rep1.bar.csv").is_file()
    win.bar_panel.by_plate.setChecked(True)              # i due punti non si salvano col video
    win.open_path(str(win.working))                       # i disegni si ricaricano da soli
    _wait(win)
    assert bar.traj is not None and bar.metrics is not None


@needs_ffmpeg
def test_export_annotated_video_from_window(win, clip, tmp_path, monkeypatch):
    import cv2

    from kinemetra.ui import annotated_export as ae

    win.open_path(str(clip))
    _wait(win)
    win.statusBar().clearMessage()
    win.export_annotated()                       # senza analisi né traiettoria: niente da fare
    assert "Niente da disegnare" in win.statusBar().currentMessage()
    _draw_lift(win, clip)
    out = tmp_path / "annotato.mp4"
    monkeypatch.setattr(ae.ExportDialog, "exec", lambda self: True)
    monkeypatch.setattr(ae.QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    win.export_annotated()
    _wait(win)
    cap = cv2.VideoCapture(str(out))
    assert cap.isOpened() and int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) == 50
    assert "Video salvato" in win.statusBar().currentMessage()


@needs_ffmpeg
def test_hide_trajectory_and_drop_it_with_the_drawings(win, clip):
    _draw_lift(win, clip)
    bar = win.bar
    win.bar_panel.show_overlay.setChecked(False)              # nascondi: i dati restano
    assert win.view._bar is None and bar.traj is not None and bar.metrics is not None
    win.bar_panel.show_overlay.setChecked(True)
    assert win.view._bar is not None
    while win.discs.ann.keyframes():                          # annulla tutti i disegni
        win.discs.undo()
    assert bar.traj is None and bar.metrics is None and win.view._bar is None
    assert win.bar_panel.table.item(0, 1).text() == "—" and win.bar_graph.isHidden()
