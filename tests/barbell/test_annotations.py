import math

import numpy as np
import pytest

from kinemetra.barbell.annotations import Annotations, annotation_path, load_annotations, save_annotations
from kinemetra.barbell.shapes import END, Disc, circle, ellipse_from_points


def _rim(d, degrees):
    t, r = math.radians(d.angle), [math.radians(q) for q in degrees]
    return [(d.cx + d.a * math.cos(q) * math.cos(t) - d.b * math.sin(q) * math.sin(t),
             d.cy + d.a * math.cos(q) * math.sin(t) + d.b * math.sin(q) * math.cos(t)) for q in r]


@pytest.mark.parametrize("angle", [0, 30, 90, 160])
def test_ellipse_from_five_points(angle):
    d = Disc(640, 400, 165, 140, angle)
    got = ellipse_from_points(_rim(d, (10, 80, 150, 220, 300)))
    assert (got.cx, got.cy, got.a, got.b) == pytest.approx((640, 400, 165, 140), abs=1e-6)
    assert got.angle == pytest.approx(angle % 180, abs=1e-6) or got.angle == pytest.approx(180, abs=1e-6)


def test_bad_points_are_refused_and_ellipse_box():
    for points in ([(0, 0), (10, 0), (20, 0), (30, 0), (40, 0)], [(5, 5)] * 5,
                   [(0, 0), (10, 0), (20, 1), (30, 0)]):
        with pytest.raises(ValueError):
            ellipse_from_points(points)
    e = Disc(50, 50, 20, 10, angle=90)
    assert e.box() == pytest.approx((40, 30, 60, 70)) and e.diameter == 40
    assert e.rho(50, 70) == pytest.approx(1) and e.rho(60, 50) == pytest.approx(1)


def test_squash_handle_keeps_major_axis():
    d = circle(0, 0, 100)
    assert d.handle() == pytest.approx((0, -100))
    side = d.squashed(80, 0)                       # schiacciato di lato: asse lungo verticale
    assert (side.a, side.b) == pytest.approx((100, 80)) and side.angle == pytest.approx(90)
    assert side.handle() == pytest.approx((80, 0))
    assert d.squashed(0, -500).b == 100


def test_interpolation_shown_and_undo():
    ann = Annotations()
    ann.set_frame(10, [circle(100, 100, 50, follow=True), circle(400, 100, 30)])
    ann.set_frame(20, [circle(100, 200, 60, follow=True)])
    mid = ann.followed_at(15)
    assert mid.cy == pytest.approx(150) and mid.a == pytest.approx(55) and mid.follow
    assert ann.followed_at(9) is None and ann.followed_at(21) is None
    discs, saved = ann.shown(15)
    assert not saved and len(discs) == 2 and discs[1].cx == 400
    held, saved = ann.shown(30)
    assert not saved and held[0].cy == 200         # dopo l'ultimo: solo una proposta
    assert ann.undo() == 20 and ann.keyframes() == [10]
    assert ann.redo() == 20 and ann.keyframes() == [10, 20]


def test_ellipse_angle_interpolates_across_180():
    ann = Annotations({0: [Disc(0, 0, 50, 40, 178, follow=True)], 2: [Disc(0, 0, 50, 40, 2, follow=True)]})
    mid = ann.followed_at(1)
    assert min(mid.angle, 180 - mid.angle) < 0.1 and mid.a == pytest.approx(50, abs=0.1)


def test_trajectory_and_file(tmp_path):
    ann = Annotations()
    for i in range(0, 51, 10):
        ann.set_frame(i, [circle(100, 100 + 30 * math.sin(math.pi * i / 50), 40, follow=True)])
    t = ann.trajectory(60, 50.0)
    assert t.valid.sum() == 51 and np.isnan(t.xy[55]).all()
    assert t.xy[20, 1] == pytest.approx(128.5, abs=1) and np.nanmedian(t.size) == pytest.approx(80)
    video = tmp_path / "a.kinemetra.mp4"
    save_annotations(video, ann)
    assert load_annotations(video).frames == ann.frames
    annotation_path(video).write_text("{rotto", encoding="utf-8")
    with pytest.raises(ValueError):
        load_annotations(video)


def test_bar_end_point_has_no_diameter():
    ann = Annotations({3: [Disc(5, 6, kind=END, follow=True)]})
    t = ann.trajectory(10, 30.0)
    assert t.valid.sum() == 1 and np.isnan(t.size[3])
    assert Annotations().trajectory(10, 30.0) is None


def test_trajectory_keeps_the_drawn_ellipse():
    ann = Annotations()
    for i in (0, 10):
        ann.set_frame(i, [Disc(50, 50 - i, 20, 10, 30.0, follow=True)])
    t = ann.trajectory(11, 30.0)
    assert t.ring[0] == pytest.approx([20, 10, 30]) and t.ring[5] == pytest.approx([20, 10, 30])
