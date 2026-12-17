"""Sezioni comprimibili e riordino della scheda Aspetto."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from kinemetra.ui.appearance_panel import AppearancePanel  # noqa: E402
from kinemetra.ui.collapsible import Section  # noqa: E402

app = QApplication.instance() or QApplication([])


def test_section_open_close():
    sec = Section("Prova", opened=False)
    sec.add(QLabel("x"))
    sec.show()
    assert not sec.is_open() and not sec.body.isVisible()
    sec.head.click()
    assert sec.is_open() and sec.body.isVisible()
    sec.head.click()
    assert not sec.body.isVisible()


def test_appearance_sections_order_and_defaults():
    ap = AppearancePanel()
    titles = [s.head.text() for s in ap.sections]
    assert titles == ["Vista", "Scheletro", "Lato lontano", "Linee e punti", "Colori", "Angoli",
                      "Ritocchi sul video"]
    assert [s.is_open() for s in ap.sections] == [True, True, False, False, False, False, False]


def test_far_section_only_with_both_sides():
    ap = AppearancePanel()
    assert ap.far_section.body.isEnabled()
    ap.side.setCurrentIndex(ap.side.findData("right"))
    assert not ap.far_section.body.isEnabled()


def test_export_button_still_emits():
    ap = AppearancePanel()
    got = []
    ap.export_requested.connect(lambda: got.append(1))
    ap.export.click()
    assert got == [1]
