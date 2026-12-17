"""Aspetto: colori una per una, spessori per lato, punti come gli angoli, stili rapidi, alone."""

import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from kinemetra.pose.skeleton import INDEX, NAMES
from kinemetra.ui.appearance_panel import AppearancePanel
from kinemetra.ui.overlay_paint import paint_skeleton
from kinemetra.ui.overlay_style import QUICK_STYLES, OverlayStyle

app = QApplication.instance() or QApplication([])


def test_head_hidden_hides_neck_point():
    st = OverlayStyle(parts=frozenset({"torso", "legs"}))
    assert st.hides_point("neck") and st.hides_point("nose") and not st.hides_point("hip_center")


def test_bone_color_override_and_width_per_side():
    st = OverlayStyle(bone_colors=(("l_hip|l_knee", "#112233"),), bone_width=2.0, width_left=5.0)
    assert st.bone_rgb("l_hip", "l_knee") == (0x11, 0x22, 0x33)
    assert st.bone_rgb("l_knee", "l_ankle") == st.line_color("l_knee")
    assert st.width_of("l_hip", "l_knee") == 5.0 and st.width_of("r_hip", "r_knee") == 2.0
    assert st.width_of("l_hip", "r_hip") == 2.0                      # osso centrale


def test_points_follow_angle_colors_by_default():
    st = OverlayStyle()
    assert st.point_mode == "angle" and st.point_rgb("l_knee") == st.line_color("l_knee")
    st = OverlayStyle(vertex_colors=(("l_knee", "#ff0000"),))
    assert st.point_rgb("l_knee") == (255, 0, 0) and st.point_rgb("l_hip") == st.line_color("l_hip")


def test_roundtrip_and_quick_looks_keep_choices():
    st = OverlayStyle(side="right", parts=frozenset({"legs"}), bone_colors=(("a|b", "#000000"),),
                      angle_colors=(("knee", "#ff00ff"),), glow=0.5, shadow=True, width_right=4.0,
                      vertex_colors=(("l_knee", "#ff0000"),))
    d = st.to_dict()
    assert "vertex_colors" not in d
    back = OverlayStyle.from_dict(d)
    assert back == OverlayStyle(**{**st.__dict__, "vertex_colors": ()})
    social = st.with_look("Social")
    assert social.side == "right" and social.parts == st.parts          # lato e parti restano
    assert social.bone_colors == () and social.glow == QUICK_STYLES["Social"]["glow"]


def _render(st, w=120, h=120):
    xy = np.full((len(NAMES), 2), np.nan)
    xy[INDEX["l_hip"]], xy[INDEX["l_knee"]] = (30, 30), (80, 90)
    img = QImage(w, h, QImage.Format.Format_RGB32)
    img.fill(0)
    p = QPainter(img)
    paint_skeleton(p, lambda x, y: QPointF(x, y), xy, np.zeros(len(NAMES), bool), st)
    p.end()
    return img


def test_glow_and_shadow_add_pixels():
    plain = _render(OverlayStyle(show_points=False))
    glow = _render(OverlayStyle(show_points=False, glow=1.0))
    count = lambda im: sum(1 for x in range(im.width()) for y in range(im.height()) if im.pixel(x, y) & 0xFFFFFF)  # noqa: E731
    assert count(glow) > 1.5 * count(plain)


def test_panel_quick_style_width_and_bone_color_roundtrip():
    ap = AppearancePanel()
    ap.width_l.setValue(4.0)
    ap.lists._set(ap.lists.bone_over, "l_hip|l_knee", "#abcdef")
    st = ap.style()
    assert st.width_left == 4.0 and st.bone_colors == (("l_hip|l_knee", "#abcdef"),)
    ap.set_style(OverlayStyle())
    assert ap.style().bone_colors == () and ap.style().width_left == 0.0
    ap.set_style(st)
    assert ap.style() == st
    ap.looks.apply("Social")
    assert ap.style().glow == QUICK_STYLES["Social"]["glow"] and ap.style().bone_colors == ()
    ap.looks.undo()                                          # torna allo stile personalizzato di prima
    assert ap.style() == st


def test_shoulder_line_uses_center_color_and_hip_center_is_optional():
    st = OverlayStyle()
    assert st.bone_rgb("l_shoulder", "r_shoulder") == st.line_color("neck")
    assert st.bone_rgb("l_hip", "l_knee") == st.line_color("l_hip")
    assert not st.show_hip_center
    xy = np.full((len(NAMES), 2), np.nan)
    xy[INDEX["hip_center"]] = (50, 50)
    count = lambda im: sum(1 for x in range(im.width()) for y in range(im.height()) if im.pixel(x, y) & 0xFFFFFF)  # noqa: E731

    def draw(style):
        img = QImage(100, 100, QImage.Format.Format_RGB32)
        img.fill(0)
        p = QPainter(img)
        paint_skeleton(p, lambda x, y: QPointF(x, y), xy, np.zeros(len(NAMES), bool), style)
        p.end()
        return count(img)

    assert draw(OverlayStyle()) == 0 and draw(OverlayStyle(show_hip_center=True)) > 0


def test_far_side_look_normal_faded_auto():
    def img(st, bad):
        xy = np.full((len(NAMES), 2), np.nan)
        xy[INDEX["r_hip"]], xy[INDEX["r_knee"]] = (20, 50), (80, 50)
        im = QImage(100, 100, QImage.Format.Format_RGB32)
        im.fill(0)
        p = QPainter(im)
        paint_skeleton(p, lambda x, y: QPointF(x, y), xy, np.full(len(NAMES), bad), st.at_frame(0, "left"))
        p.end()
        return im.pixelColor(50, 50).red() + im.pixelColor(50, 50).green() + im.pixelColor(50, 50).blue()

    base = OverlayStyle(show_points=False)                       # lato vicino = sinistro: il destro e' lontano
    normal = img(OverlayStyle(show_points=False, far_look="normal"), True)
    faded = img(OverlayStyle(show_points=False, far_look="faded", far_opacity=0.3), True)
    auto = img(base, True)
    assert normal > 2.5 * faded > 0 and normal > auto             # incerto + "normale" resta pieno


def test_points_of_far_side_take_mirrored_angle_color():
    st = OverlayStyle(vertex_colors=(("l_knee", "#00ff00"), ("r_knee", "#00ff00")))
    assert st.point_rgb("r_knee") == (0, 255, 0)


def test_saved_looks_roundtrip_and_undo(tmp_path, monkeypatch):
    monkeypatch.setenv("KINEMETRA_LOOKS", str(tmp_path))
    ap = AppearancePanel()
    ap.glow.setValue(0.7)
    ap.width_r.setValue(3.5)
    ap.side.setCurrentIndex(ap.side.findData("right"))
    assert ap.looks.save_current("Il mio stile") == "Il mio stile"
    assert "★ Il mio stile" in [ap.looks.combo.itemText(i) for i in range(ap.looks.combo.count())]
    ap.looks.apply("Minimale")
    assert ap.style().glow == 0.0
    ap.looks.apply("★ Il mio stile")
    assert ap.style().glow == 0.7 and ap.style().width_right == 3.5
    assert ap.style().side == "right"                            # il lato non e' parte dello stile
    ap.looks.delete_one("Il mio stile")
    assert ap.looks.combo.count() == 1 + len(QUICK_STYLES)


def test_hiding_torso_keeps_knee_angle_but_hides_hip_angle():
    st = OverlayStyle(parts=frozenset({"head", "arms", "forearms", "legs", "feet"}))   # senza busto
    knee = ["r_hip", "r_knee", "r_ankle"]
    hip = ["r_shoulder", "r_hip", "r_knee"]
    ankle = ["r_ankle", "r_knee", "r_heel", "r_toe"]
    assert not st.angle_hidden("joint", knee) and st.angle_hidden("joint", hip)
    assert not st.angle_hidden("lines", ankle)
    assert OverlayStyle(parts=frozenset({"legs"})).angle_hidden("lines", ankle)    # senza piedi sparisce


def test_arc_options_roundtrip_and_hyperextension_arc_continues():
    from kinemetra.ui.angle_overlay import AngleLabel, paint_angles

    st = OverlayStyle(arc_width=4.0, arc_radius=1.5, arc_fill=0.3, box_opacity=0.2, arc_show=True)
    assert OverlayStyle.from_dict(st.to_dict()) == st
    ap = AppearancePanel()
    ap.set_style(st)
    assert ap.style().arc_width == 4.0 and ap.style().arc_fill == 0.3 and ap.style().box_opacity == 0.2

    def arc_pixels(value, style):
        # ginocchio dritto in verticale: raggi opposti (angolo vicino a 180)
        lab = AngleLabel("joint", ((50, 10), (52, 50), (50, 90)), "x", "#ffffff", False, False, value)
        im = QImage(120, 120, QImage.Format.Format_RGB32)
        im.fill(0)
        p = QPainter(im)
        paint_angles(p, [lab], lambda x, y: QPointF(x, y), style)
        p.end()
        return im

    base = OverlayStyle(angle_box=False)
    off = arc_pixels(175.0, OverlayStyle(angle_box=False, arc_show=False))
    a175, a185 = arc_pixels(175.0, base), arc_pixels(185.0, base)
    count = lambda im: sum(1 for x in range(120) for y in range(120) if im.pixel(x, y) & 0xFFFFFF)  # noqa: E731
    assert count(a175) > count(off)                         # con arco: piu' pixel
    # a 185 l'arco passa dall'altra parte (stesso verso di flessione), a 175 resta dalla parte corta
    side = lambda im: sum(1 for x in range(120) for y in range(120) if im.pixel(x, y) & 0xFFFFFF and x > 52)  # noqa: E731
    assert (side(a175) > 0) != (side(a185) > 0) or side(a175) != side(a185)


def test_hidden_angles_roundtrip_and_not_part_of_looks():
    import json
    from dataclasses import replace

    st = replace(OverlayStyle(), hidden_angles=("knee", "hip"))
    assert OverlayStyle.from_dict(json.loads(json.dumps(st.to_dict()))).hidden_angles == ("knee", "hip")
    assert "hidden_angles" not in st.look_dict()
    assert st.with_look("Social").hidden_angles == ("knee", "hip")


def _angle_img(style, phase):
    from PySide6.QtGui import QColor

    from kinemetra.ui.angle_overlay import AngleLabel, paint_angles

    img = QImage(100, 100, QImage.Format.Format_RGB32)
    img.fill(QColor(0, 0, 0))
    lab = AngleLabel("joint", ((50, 10), (50, 50), (90, 50)), "90", "#ff0000", value=90.0)
    p = QPainter(img)
    paint_angles(p, [lab], lambda x, y: QPointF(x, y), style, phase)
    p.end()
    return img


def _red(img, x, y):
    return img.pixelColor(x, y).red() > 150


def test_arc_under_is_drawn_only_in_the_under_phase():
    from dataclasses import replace

    st = replace(OverlayStyle(), arc_under=True)
    assert _red(_angle_img(st, "under"), 61, 39) and not _red(_angle_img(st, "over"), 61, 39)
    plain = OverlayStyle()
    assert not _red(_angle_img(plain, "under"), 61, 39) and _red(_angle_img(plain, "over"), 61, 39)


def test_arc_bones_colors_the_segments_inside_the_protractor():
    from dataclasses import replace

    assert not _red(_angle_img(OverlayStyle(), "over"), 50, 42)
    assert _red(_angle_img(replace(OverlayStyle(), arc_bones=True), "over"), 50, 42)


def test_element_edit_through_panel_reaches_style_and_paint():
    import numpy as np

    ap = AppearancePanel()
    ap.edit_element("point", "l_knee", color="#112233", size=9.0)
    ap.edit_element("bone", "l_hip|l_knee", color="#445566", size=6.0)
    ap.edit_element("point", "nose", hide=True)
    st = ap.style()
    assert st.size_of("l_knee") == 9.0 and st.width_of("l_hip", "l_knee") == 6.0
    assert st.bone_rgb("l_hip", "l_knee") == (0x44, 0x55, 0x66) and st.point_hidden("nose")
    ap.edit_element("point", "l_knee", reset=True)
    assert ap.style().size_of("l_knee") == ap.style().point_size
    ap.edits.clear()
    ap._sync()
    assert not ap.style().hidden_points
    assert np is not None


def test_hidden_elements_listed_and_shown_again_one_by_one():
    ap = AppearancePanel()
    ap.edit_element("point", "nose", hide=True)
    ap.edit_element("bone", "neck|nose", hide=True)
    ap.edit_element("point", "l_knee", size=8.0)
    assert ap.style().hidden_points == ("nose",) and ap.hidden.isHidden() is False
    ap.hidden.show_requested.emit("point", "nose")
    st = ap.style()
    assert st.hidden_points == () and st.hidden_bones == ("neck|nose",) and st.size_of("l_knee") == 8.0
