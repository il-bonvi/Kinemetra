import math

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from kinemetra.barbell.disc_follow import follow_disc
from kinemetra.barbell.shapes import circle

R = 60


def _center(i):
    return 320 + 15 * math.sin(i / 8), 340 - 6.0 * i


def _frame(i, hidden=False):
    rng = np.random.default_rng(1)
    img = cv2.GaussianBlur(rng.integers(60, 120, (480, 640), np.uint8), (7, 7), 0)
    cx, cy = _center(i)
    if not hidden:
        p = (int(round(cx * 16)), int(round(cy * 16)))
        cv2.circle(img, p, R * 16, 25, -1, cv2.LINE_AA, 4)
        cv2.circle(img, p, 12 * 16, 190, -1, cv2.LINE_AA, 4)
        t = i / 5                                              # la scritta ruota col disco
        cv2.putText(img, "20", (int(cx + 30 * math.cos(t)) - 15, int(cy + 30 * math.sin(t))),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, 220, 2)
    return img


def test_follows_a_moving_turning_disc():
    out = dict(follow_disc(_frame, 0, 30, circle(*_center(0), R)))
    assert sorted(out) == list(range(1, 31))
    errors = [math.dist((d.cx, d.cy), _center(i)) for i, d in out.items()]
    assert max(errors) < 2.0 and all(d.auto and d.follow and d.a == R for d in out.values())


def test_stops_when_the_disc_disappears():
    out = dict(follow_disc(lambda i: _frame(i, hidden=i >= 12), 0, 30, circle(*_center(0), R)))
    assert sorted(out) == list(range(1, 12))


def test_hand_drawn_frames_are_left_alone():
    keep = {10: circle(*_center(10), R, follow=True)}
    out = dict(follow_disc(_frame, 0, 20, circle(*_center(0), R), keep))
    assert 10 not in out and sorted(out) == [i for i in range(1, 21) if i != 10]


def test_disc_partly_outside_the_picture():
    def low(i):
        return np.roll(_frame(i), 110, axis=0)[:, :]

    cx, cy = _center(0)
    img = low(0)[:470]
    out = dict(follow_disc(lambda i: low(i)[:470], 0, 10, circle(cx, cy + 110, R)))
    assert img.shape[0] < cy + 110 + R and len(out) == 10
