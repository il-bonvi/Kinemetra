import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from kinemetra.ui.transport import REPEAT_DELAY_MS, TransportBar  # noqa: E402

app = QApplication.instance() or QApplication([])


def _button(bar, text):
    return next(b for b in bar.findChildren(QPushButton) if b.text() == text)


def test_step_buttons_repeat_while_held():
    bar = TransportBar()
    bar.show()
    steps = []
    bar.step.connect(steps.append)
    b = _button(bar, "+1")
    QTest.mousePress(b, Qt.MouseButton.LeftButton)
    QTest.qWait(REPEAT_DELAY_MS + 500)
    QTest.mouseRelease(b, Qt.MouseButton.LeftButton)
    held = len(steps)
    assert held >= 5 and set(steps) == {1}                 # il primo passo subito, poi la ripetizione
    QTest.qWait(200)
    assert len(steps) == held                              # rilasciato: si ferma


def test_single_click_is_one_step_and_other_buttons_do_not_repeat():
    bar = TransportBar()
    bar.show()
    steps = []
    bar.step.connect(steps.append)
    QTest.mouseClick(_button(bar, "−10"), Qt.MouseButton.LeftButton)
    assert steps == [-10]
    for text in ("−10", "−1", "+1", "+10"):
        assert _button(bar, text).autoRepeat()
    for text in ("▶", "⏮", "⏭"):
        assert not _button(bar, text).autoRepeat()
