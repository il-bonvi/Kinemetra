"""Una riga della barra di importazione: miniatura, nome del file, atleta, alzata, data, carico."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QFontMetrics, QImage, QPixmap
from PySide6.QtWidgets import QDateEdit, QDoubleSpinBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from kinemetra.catalog import Catalog, LiftEntry
from kinemetra.ui import thumbs
from kinemetra.ui.kit import Chip, Picker

THUMB_W, THUMB_H = 56, 36


class DayField(QWidget):
    """Data con calendario e chip «Senza data»."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.edit = QDateEdit(QDate.currentDate())
        self.edit.setCalendarPopup(True)
        self.edit.setDisplayFormat("dd/MM/yyyy")
        self.none = Chip("Senza data")
        self.none.toggled.connect(lambda on: self.edit.setEnabled(not on))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addWidget(self.edit)
        lay.addWidget(self.none)

    def value(self) -> date | None:
        d = self.edit.date()
        return None if self.none.isChecked() else date(d.year(), d.month(), d.day())

    def set_value(self, d: date | None) -> None:
        self.none.setChecked(d is None)
        if d is not None:
            self.edit.setDate(QDate(d.year, d.month, d.day))


class ImportRow(QWidget):
    """Con `source` importa un file; con `entry` modifica un'alzata già nel catalogo."""

    def __init__(self, catalog: Catalog, *, source: str = "", entry: LiftEntry | None = None, parent=None) -> None:
        super().__init__(parent)
        self.source, self.entry = source, entry
        self.pic = QLabel()
        self.pic.setObjectName("RowThumb")
        self.pic.setFixedSize(THUMB_W, THUMB_H)
        self.pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name = entry.video if entry else Path(source).name
        self.name = QLabel()
        self.name.setToolTip(name)
        self.name.setMinimumWidth(110)
        self.name.setMaximumWidth(170)
        self.name.setText(QFontMetrics(self.name.font()).elidedText(name, Qt.TextElideMode.ElideMiddle, 160))
        self.athlete = Picker("Atleta", catalog.athletes())
        self.lift = Picker("Alzata", catalog.lifts())
        self.day = DayField()
        self.load = QDoubleSpinBox()
        self.load.setRange(0, 1000)
        self.load.setDecimals(1)
        self.load.setSingleStep(2.5)
        self.load.setSuffix(" kg")
        self.load.setSpecialValueText("carico")
        self.load.setFixedWidth(84)
        self.error = QLabel()
        self.error.setObjectName("RowError")
        self.error.hide()
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        for w, stretch in ((self.pic, 0), (self.name, 0), (self.athlete, 3), (self.lift, 3), (self.day, 0), (self.load, 0)):
            top.addWidget(w, stretch)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(2)
        lay.addLayout(top)
        lay.addWidget(self.error)
        if entry:
            self.athlete.set_value(entry.athlete)
            self.lift.set_value(entry.lift)
            self.day.set_value(entry.day)
            self.load.setValue(entry.load_kg or 0.0)
            thumbs.shared().request(str(entry.folder), entry.video_path, entry.folder / thumbs.NAME)
            self._key = str(entry.folder)
        else:
            self.day.set_value(_file_day(source))
            thumbs.shared().request(f"import:{source}", Path(source))
            self._key = f"import:{source}"
        thumbs.shared().ready.connect(self._on_thumb)

    def _on_thumb(self, key: str, img: QImage) -> None:
        if key == self._key and not img.isNull():
            self.pic.setPixmap(QPixmap.fromImage(img).scaled(THUMB_W, THUMB_H, Qt.AspectRatioMode.KeepAspectRatio,
                                                             Qt.TransformationMode.SmoothTransformation))

    def values(self) -> dict:
        return {"athlete": self.athlete.value(), "day": self.day.value(), "lift": self.lift.value(),
                "load_kg": self.load.value() or None}

    def show_error(self, text: str) -> None:
        self.error.setText(text)
        self.error.setVisible(bool(text))


def _file_day(path: str) -> date | None:
    """Data proposta: quella del file (di solito il giorno delle riprese)."""
    try:
        return datetime.fromtimestamp(Path(path).stat().st_mtime).date()
    except OSError:
        return None
