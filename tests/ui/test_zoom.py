import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kinemetra.pose.skeleton import N_POINTS  # noqa: E402
from kinemetra.ui.video_view import VideoView  # noqa: E402
from kinemetra.ui.zoom import MAX_ZOOM, ZoomState  # noqa: E402

app = QApplication.instance() or QApplication([])
SIZE, PANE = (160.0, 120.0), (640.0, 480.0)
BASE = 4.0                                               # 640 / 160


def test_zoom_state_keeps_point_under_cursor():
    z = ZoomState()
    z.reset(*SIZE)
    v = (z.cx + 100 / (BASE * z.zoom), z.cy - 60 / (BASE * z.zoom))     # punto sotto (100, -60)
    assert z.zoom_at(2.0, (100, -60), BASE, SIZE, PANE)
    assert (z.cx + 100 / (BASE * z.zoom), z.cy - 60 / (BASE * z.zoom)) == pytest.approx(v)
    assert z.zoom == 2.0


def test_zoom_state_limits_and_clamp():
    z = ZoomState()
    z.reset(*SIZE)
    assert not z.zoom_at(0.5, (0, 0), BASE, SIZE, PANE)                 # già al minimo
    for _ in range(20):
        z.zoom_at(2.0, (0, 0), BASE, SIZE, PANE)
    assert z.zoom == MAX_ZOOM
    z.pan(10_000, -10_000, BASE, SIZE, PANE)                           # oltre il bordo: si ferma
    x0, y0, x1, y1 = z.region(BASE, SIZE, PANE)
    assert x0 == 0 and y1 == SIZE[1] and x1 - x0 == pytest.approx(PANE[0] / (BASE * MAX_ZOOM))


def _view(w=160, h=120, size=(640, 480)):
    v = VideoView()
    v.resize(*size)
    v.set_frame(np.zeros((h, w, 3), np.uint8))
    return v


def test_view_zoom_and_reset():
    v = _view()
    assert v.zoom == 1.0 and v._rects()[0].width() == pytest.approx(640)
    pos = QPointF(100, 100)
    r = v._rects()[0]
    before = ((pos.x() - r.left()) / r.width() * 160, (pos.y() - r.top()) / r.height() * 120)
    v.zoom_by(2.0, pos)
    r = v._rects()[0]
    after = ((pos.x() - r.left()) / r.width() * 160, (pos.y() - r.top()) / r.height() * 120)
    assert after == pytest.approx(before)                              # il punto sotto il cursore resta lì
    x0, y0, x1, y1 = v._region
    assert 80 <= x1 - x0 <= 81 and 60 <= y1 - y0 <= 61                 # ritaglio a piena risoluzione
    assert (v._img.width(), v._img.height()) == (x1 - x0, y1 - y0)     # (un pixel in più se il bordo cade a metà)
    v.reset_zoom()
    assert v.zoom == 1.0 and v._region == (0, 0, 160, 120)


def test_view_pan_stays_inside_video():
    v = _view()
    v.pan_by(-50, 0)
    assert v._region == (0, 0, 160, 120)                               # senza zoom non si sposta
    v.zoom_by(4.0)
    v.pan_by(100_000, 100_000)
    r = v._rects()[0]
    assert r.left() == pytest.approx(0) and r.top() == pytest.approx(0)
    v.pan_by(-100_000, -100_000)
    r = v._rects()[0]
    assert r.right() == pytest.approx(640) and r.bottom() == pytest.approx(480)


def test_view_zoom_resets_on_new_size_and_clear():
    v = _view()
    v.zoom_by(3.0)
    v.set_frame(np.zeros((120, 160, 3), np.uint8))                     # altro frame, stessa misura
    assert v.zoom == pytest.approx(3.0)                                # lo zoom resta scorrendo i frame
    v.set_frame(np.zeros((90, 200, 3), np.uint8))                      # altro video
    assert v.zoom == 1.0
    v.zoom_by(2.0)
    v.clear()
    assert v.zoom == 1.0


def test_view_side_mode_clips_and_paints():
    v = _view()
    v.set_view_mode("side")
    v.set_skeleton(np.full((N_POINTS, 2), 80.0))
    v.zoom_by(3.0, QPointF(500, 200))                                  # cursore nel riquadro destro
    assert v.zoom == pytest.approx(3.0)
    assert not v.grab().isNull()                                       # il disegno con zoom non cade


def test_wheel_zooms_at_cursor():
    v = _view()
    ev = QWheelEvent(QPointF(320, 240), QPointF(320, 240), QPoint(0, 0), QPoint(0, 120),
                     Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                     Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(v, ev)
    assert v.zoom == pytest.approx(1.25)
    ev_out = QWheelEvent(QPointF(320, 240), QPointF(320, 240), QPoint(0, 0), QPoint(0, -120),
                         Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                         Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(v, ev_out)
    assert v.zoom == pytest.approx(1.0)
