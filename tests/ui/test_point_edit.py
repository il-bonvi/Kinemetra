import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kinemetra.pose.skeleton import INDEX, N_POINTS  # noqa: E402
from kinemetra.ui.video_view import VideoView  # noqa: E402

app = QApplication.instance() or QApplication([])


def _ev(kind, pos, button=Qt.MouseButton.LeftButton, buttons=Qt.MouseButton.LeftButton,
        mods=Qt.KeyboardModifier.NoModifier):
    return QMouseEvent(kind, QPointF(*pos), QPointF(*pos), button, buttons, mods)


def _view():
    v = VideoView()
    v.resize(640, 480)
    v.set_frame(np.zeros((120, 160, 3), np.uint8))
    xy = np.full((N_POINTS, 2), np.nan)
    xy[INDEX["l_ankle"]] = (40, 100)
    xy[INDEX["l_knee"]] = (60, 60)
    v.set_skeleton(xy)
    return v


def _widget(v, name):
    q = v._to_widget(*v._skeleton[0][INDEX[name]], v._rects()[1])
    return q.x(), q.y()


def _drag(v, start, end, mods=Qt.KeyboardModifier.NoModifier):
    app.sendEvent(v, _ev(QEvent.Type.MouseButtonPress, start, mods=mods))
    app.sendEvent(v, _ev(QEvent.Type.MouseMove, end, Qt.MouseButton.NoButton, mods=mods))
    app.sendEvent(v, _ev(QEvent.Type.MouseButtonRelease, end, buttons=Qt.MouseButton.NoButton, mods=mods))


def test_drag_point_emits_new_position_once():
    v = _view()
    v.editor.set_enabled(True)
    got, sel = [], []
    v.editor.moved.connect(lambda n, x, y: got.append((n, x, y)))
    v.editor.selected.connect(sel.append)
    x, y = _widget(v, "l_ankle")
    _drag(v, (x + 2, y), (x + 40, y - 20))                    # 40 px a destra e 20 in alto sullo schermo
    assert sel == [["l_ankle"]] and len(got) == 1
    n, nx, ny = got[0]
    assert (n, round(nx, 1), round(ny, 1)) == ("l_ankle", 50.0, 95.0)    # scala 4: 10 px e 5 px del video
    assert v.editor.names == ["l_ankle"]


def test_click_without_move_only_selects_and_empty_click_deselects():
    v = _view()
    v.editor.set_enabled(True)
    got, sel = [], []
    v.editor.moved.connect(lambda *a: got.append(a))
    v.editor.selected.connect(sel.append)
    x, y = _widget(v, "l_knee")
    _drag(v, (x, y), (x, y))
    assert sel == [["l_knee"]] and got == []
    _drag(v, (500, 400), (500, 400))
    assert sel == [["l_knee"], []] and v.editor.names == []


def test_disabled_editor_ignores_mouse():
    v = _view()
    got = []
    v.editor.moved.connect(lambda *a: got.append(a))
    x, y = _widget(v, "l_ankle")
    _drag(v, (x, y), (x + 30, y))
    assert got == []


def test_drag_stays_inside_video_and_paints_marks():
    v = _view()
    v.editor.set_enabled(True)
    got = []
    v.editor.moved.connect(lambda n, x, y: got.append((x, y)))
    x, y = _widget(v, "l_ankle")
    _drag(v, (x, y), (-300, 900))
    assert got[0] == (0.0, 120.0)                              # tenuto dentro al video
    v.editor.set_marks({"l_ankle": "corrected", "l_knee": "occluded"}, ("Frame confermato", QColor(80, 200, 120)))
    v.editor.set_selected(["l_knee", "l_ankle"])
    assert not v.grab().isNull()


def test_box_and_ctrl_click_select_many_and_drag_keeps_them():
    v = _view()
    v.editor.set_enabled(True)
    moved = []
    v.editor.moved.connect(lambda n, x, y: moved.append(n))
    ctrl = Qt.KeyboardModifier.ControlModifier
    _drag(v, (5, 5), (630, 475))                                # riquadro su tutto il video
    assert sorted(v.editor.names) == ["l_ankle", "l_knee"] and moved == []
    knee = _widget(v, "l_knee")
    _drag(v, knee, knee, ctrl)
    assert v.editor.names == ["l_ankle"]
    _drag(v, knee, knee, ctrl)
    assert v.editor.names == ["l_ankle", "l_knee"]
    x, y = _widget(v, "l_ankle")
    _drag(v, (x, y), (x + 20, y))                               # trascinarne uno non perde la scelta
    assert moved == ["l_ankle"] and v.editor.names == ["l_ankle", "l_knee"]
    knee = _widget(v, "l_knee")
    _drag(v, knee, knee)                                        # clic semplice: solo quello
    assert v.editor.names == ["l_knee"]
