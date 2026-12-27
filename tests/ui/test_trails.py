import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")
pytest.importorskip("pyqtgraph")

import numpy as np
from conftest import needs_ffmpeg
from test_analysis import _open, _wait, win  # noqa: F401  (win è una fixture)

from kinemetra.pose.skeleton import INDEX, N_POINTS
from kinemetra.ui.appearance_link import look_path
from kinemetra.ui.overlay_style import OverlayStyle
from kinemetra.ui.trail_paint import video_trails


def test_la_scia_resta_dentro_la_rep():
    points = np.zeros((20, N_POINTS, 2))
    points[:, INDEX["r_hip"], 0] = np.arange(20)
    bad = np.zeros((20, N_POINTS), bool)
    grow = OverlayStyle(trail="grow", trail_joints=("hip",))
    spans = [(2, 6), (6, 9)]
    assert video_trails(points, bad, "right", spans, 4, grow)[0][0][:, 0].tolist() == [2, 3, 4]
    assert video_trails(points, bad, "right", spans, 6, grow)[0][0][:, 0].tolist() == [6]
    assert video_trails(points, bad, "right", spans, 15, grow) == []          # fuori dalle rep
    assert len(video_trails(points, bad, "right", [], 15, grow)[0][0]) == 16  # senza rep: tutto il video
    full = OverlayStyle(trail="full")
    assert len(video_trails(points, bad, "right", spans, 3, full)) == 3
    assert video_trails(points, bad, "right", spans, 3, OverlayStyle()) == []
    saved = OverlayStyle(trail="full", trail_joints=("knee",)).to_dict()
    assert OverlayStyle.from_dict(saved).trail_joints == ("knee",)


@needs_ffmpeg
def test_scie_sul_video_con_w_salvate_per_video(win, clip):  # noqa: F811
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.analyze()
    _wait(win)
    box = win.appearance.trails
    assert win.appearance.style().trail == "off" and not win.view._trails[0]
    win.player.seek(10)
    box.toggle()
    assert win.appearance.style().trail == "grow" and len(win.view._trails[0]) == 3
    assert '"trail": "grow"' in look_path(win.working).read_text(encoding="utf-8")
    win.view.grab()
    win.set_in()
    win.player.seek(20)
    win.set_out()
    win.reps.mark()                              # ora la scia vale solo dentro la rep
    assert len(win.view._trails[0][0][0]) == 11
    win.player.seek(30)
    assert not win.view._trails[0]
    box.toggle()
    assert win.appearance.style().trail == "off"


def test_una_scia_lunga_si_disegna_in_fretta():
    """Un unico tracciato lungo bloccava l'interfaccia (quasi un secondo a ridisegno)."""
    import time

    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import QApplication

    from kinemetra.ui.trail_paint import paint_trails, thin

    QApplication.instance() or QApplication([])
    rng = np.random.default_rng(0)
    turn = np.arange(3000) / 150 * 2 * np.pi
    xy = np.c_[500 + 80 * np.sin(turn), 450 + 250 * np.cos(turn)] + rng.normal(0, 30, (3000, 2))
    img = QImage(1200, 900, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    start = time.perf_counter()
    paint_trails(p, QPointF, [(xy, np.zeros(3000, bool))] * 3, QColor("#4ea8ff"))
    spent = time.perf_counter() - start
    p.end()
    assert spent < 0.4
    assert any(img.pixelColor(x, y).alpha() for x in range(560, 601) for y in range(440, 461))
    still = np.full((100, 2), 10.0)
    assert len(thin(still, np.zeros(100, bool))[0]) == 2
