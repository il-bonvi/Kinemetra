import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QPointF

from kinemetra.ui.angle_overlay import free_rect


def test_i_valori_non_si_coprono():
    taken = []
    for _ in range(6):                      # sei valori nello stesso punto
        rect = free_rect(QPointF(100, 100), 40, 16, taken)
        assert not any(rect.intersects(t) for t in taken)
        taken.append(rect)
    assert taken[0].center() == QPointF(100, 100)
