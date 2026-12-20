import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from kinemetra.ui.transport import REPEAT_DELAY_MS, TransportBar  # noqa: E402

app = QApplication.instance() or QApplication([])


def _button(bar, name):
    return next(b for b in bar.findChildren(QPushButton) if b.accessibleName() == name)


def test_step_buttons_repeat_while_held():
    bar = TransportBar()
    bar.show()
    steps = []
    bar.step.connect(steps.append)
    b = _button(bar, "next")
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
    QTest.mouseClick(_button(bar, "prev10"), Qt.MouseButton.LeftButton)
    assert steps == [-10]
    for text in ("prev10", "prev", "next", "next10"):
        assert _button(bar, text).autoRepeat()
    for text in ("play", "first", "last", "minus", "plus"):
        assert not _button(bar, text).autoRepeat()


def test_speed_combo_custom_value_and_never_stays_in_edit_mode():
    from kinemetra.ui.speed_combo import CUSTOM, SpeedCombo
    c = SpeedCombo(1.0)
    got = []
    c.value_changed.connect(got.append)
    assert not c.isEditable() and c.itemText(c.count() - 1) == CUSTOM
    c.activated.emit(c.count() - 1)                       # «Personalizzata…»
    assert c.isEditable()
    c.lineEdit().setText("0,35")
    c.lineEdit().returnPressed.emit()
    QTest.qWait(50)
    assert got == [0.35] and not c.isEditable() and c.currentText() == "0,35x"
    c.activated.emit(c.count() - 1)                       # clic altrove: si chiude senza cambiare
    c.lineEdit().setText("1,5")
    c._end_custom()
    assert not c.isEditable() and c.value() == 0.35 and got == [0.35]
    c.activated.emit(c.count() - 1)
    c.lineEdit().setText("9")                             # fuori limite: torna com'era
    c.lineEdit().returnPressed.emit()
    QTest.qWait(50)
    assert c.value() == 0.35 and not c.isEditable()
