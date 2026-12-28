"""Sezioni comprimibili e riordino della scheda Aspetto."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from kinemetra.ui.appearance_panel import AppearancePanel  # noqa: E402
from kinemetra.ui.kit import Section  # noqa: E402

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
    assert titles == ["Angoli e grafico", "Vista", "Bilanciere", "Scie", "Scheletro", "Aspetto del lato lontano", "Linee e punti",
                      "Segmenti e angoli", "Valori e archi", "Ritocchi sul video"]
    assert [s.is_open() for s in ap.sections] == [True, True, True, False, True, False, False, False, False, False]


def test_far_section_only_with_both_sides():
    ap = AppearancePanel()
    assert ap.far_section.body.isEnabled()
    ap.side.setCurrentIndex(ap.side.findData("near"))
    assert not ap.far_section.body.isEnabled()


def test_export_button_still_emits():
    ap = AppearancePanel()
    got = []
    ap.export_requested.connect(lambda: got.append(1))
    ap.export.click()
    assert got == [1]


def test_color_picker_hex_and_fold():
    from PySide6.QtWidgets import QApplication
    from kinemetra.ui.appearance_colors import ColorLists
    from kinemetra.ui.color_picker import ColorPicker, parse_hex
    QApplication.instance() or QApplication([])
    assert parse_hex("#ABCDEF") == "#abcdef" and parse_hex("abcdef") == "#abcdef" and parse_hex("#abc") is None
    got = []
    p = ColorPicker("#ffffff")
    p.picked.connect(got.append)
    p.hex.setText("#112233")
    p._apply_hex()
    assert got == ["#112233"]
    lists = ColorLists.__new__(ColorLists)
    from kinemetra.ui.appearance_colors import _Fold
    f = _Fold("x")
    assert not f.is_open() and not hasattr(f, "isCheckable")
    f.head.setChecked(True)
    assert f.is_open()
