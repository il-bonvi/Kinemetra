from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QComboBox, QDoubleSpinBox, QSpinBox, QVBoxLayout, QWidget

from kinemetra.ui import wheel_guard
from kinemetra.ui.scroll import scrollable

app = QApplication.instance() or QApplication([])


def _wheel(w):
    pos = QPointF(w.width() / 2, w.height() / 2)
    ev = QWheelEvent(pos, w.mapToGlobal(pos), QPoint(0, 0), QPoint(0, 120), Qt.MouseButton.NoButton,
                     Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    app.sendEvent(w, ev)


def test_wheel_does_not_change_unfocused_spin_but_does_when_clicked():
    wheel_guard.install()
    inner = QWidget()
    lay = QVBoxLayout(inner)
    spin = QDoubleSpinBox()
    spin.setValue(1.0)
    spin.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
    lay.addWidget(spin)
    lay.addStretch(1)
    area = scrollable(inner)
    area.resize(300, 200)
    area.show()
    app.processEvents()
    _wheel(spin)
    assert spin.value() == 1.0                      # non selezionata: la rotella non la cambia
    spin.setFocus()
    app.processEvents()
    _wheel(spin)
    assert spin.value() > 1.0                       # selezionata col clic: vale


def test_the_wheel_alone_cannot_select_a_box():
    wheel_guard.install()
    holder = QWidget()
    lay = QVBoxLayout(holder)
    boxes = [QDoubleSpinBox(), QSpinBox(), QComboBox()]
    for w in boxes:
        lay.addWidget(w)
    holder.show()
    app.processEvents()
    assert all(w.focusPolicy() == Qt.FocusPolicy.StrongFocus for w in boxes)
    holder.close()
