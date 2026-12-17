import json
from dataclasses import replace

import numpy as np

from kinemetra.pose.skeleton import INDEX, N_POINTS
from kinemetra.ui.element_edits import ElementEdits
from kinemetra.ui.hit_test import hit
from kinemetra.ui.overlay_style import OverlayStyle


def _pose():
    xy = np.full((N_POINTS, 2), np.nan)
    xy[INDEX["l_hip"]] = (100, 100)
    xy[INDEX["l_knee"]] = (100, 200)
    xy[INDEX["l_ankle"]] = (100, 300)
    return xy, np.zeros(N_POINTS, bool)


def _hit(st, pos):
    xy, bad = _pose()
    return hit(xy, bad, lambda x, y: (x, y), st, pos)


def test_point_wins_near_a_joint_and_line_between():
    st = OverlayStyle()
    assert _hit(st, (103, 202)) == ("point", "l_knee")
    assert _hit(st, (104, 150)) == ("bone", "l_hip|l_knee")
    assert _hit(st, (200, 150)) is None


def test_hidden_or_off_elements_are_not_hit():
    st = replace(OverlayStyle(), hidden_points=("l_knee",))
    assert _hit(st, (100, 200)) in (("bone", "l_hip|l_knee"), ("bone", "l_knee|l_ankle"))
    assert _hit(replace(OverlayStyle(), hidden_bones=("l_hip|l_knee",)), (100, 150)) is None
    assert _hit(replace(OverlayStyle(), parts=frozenset()), (100, 200)) is None
    assert _hit(replace(OverlayStyle(), side="right"), (100, 200)) is None


def test_edits_roundtrip_through_style_and_json():
    e = ElementEdits()
    e.bone_width["l_hip|l_knee"] = 7.0
    e.point_color["l_knee"] = "#112233"
    e.point_size["l_knee"] = 9.0
    e.point_hidden.add("nose")
    e.bone_hidden.add("neck|nose")
    st = replace(OverlayStyle(), **e.kwargs())
    assert st.width_of("l_hip", "l_knee") == 7.0 and st.size_of("l_knee") == 9.0
    assert st.point_rgb("l_knee") == (0x11, 0x22, 0x33)
    assert st.point_hidden("nose") and st.bone_hidden("neck", "nose")
    back = OverlayStyle.from_dict(json.loads(json.dumps(st.to_dict())))
    f = ElementEdits()
    f.load(back)
    assert f.kwargs() == e.kwargs()
    f.reset("point", "l_knee")
    assert "l_knee" not in f.point_color and f.count_hidden() == 2
    f.clear()
    assert f.kwargs() == ElementEdits().kwargs()
