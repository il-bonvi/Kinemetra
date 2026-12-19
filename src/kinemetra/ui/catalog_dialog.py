"""Finestrella per i dati di un'alzata: atleta, data, alzata, carico (e il video, se si importa)."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QVBoxLayout, QWidget)

from kinemetra.ui import theme
from kinemetra.catalog import UNCATEGORIZED, Catalog, LiftEntry

HINT = ("Ogni video sta nel catalogo. Se non sai atleta o alzata lascia «{u}»: "
        "potrai cambiarli quando vuoi dal catalogo.").format(u=UNCATEGORIZED)


class LiftDialog(QDialog):
    """Con `entry` modifica i dati di un'alzata; senza, importa un video nel catalogo."""

    def __init__(self, catalog: Catalog, entry: LiftEntry | None = None, video: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Dati dell'alzata" if entry else "Metti il video nel catalogo")
        self.setMinimumWidth(440)
        self._entry = entry
        form = QFormLayout()
        self.path = QLineEdit(video)
        self.path.setPlaceholderText("Scegli il video…")
        pick = QPushButton("Sfoglia…")
        pick.clicked.connect(self._browse)
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(self.path, 1)
        rl.addWidget(pick)
        self.move_file = QCheckBox("Sposta il video invece di copiarlo")
        self.athlete = self._combo(catalog.athletes(), UNCATEGORIZED)
        self.lift = self._combo(catalog.lifts(), UNCATEGORIZED)
        self.day = QDateEdit(QDate.currentDate())
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat("dd/MM/yyyy")
        self.no_day = QCheckBox("Senza data")
        self.no_day.toggled.connect(lambda on: self.day.setEnabled(not on))
        drow = QWidget()
        dl = QHBoxLayout(drow)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.addWidget(self.day, 1)
        dl.addWidget(self.no_day)
        self.load = QDoubleSpinBox()
        self.load.setRange(0, 1000)
        self.load.setDecimals(1)
        self.load.setSingleStep(2.5)
        self.load.setSuffix(" kg")
        self.load.setSpecialValueText("non indicato")
        if entry is None:
            form.addRow("Video", row)
            form.addRow("", self.move_file)
        form.addRow("Atleta", self.athlete)
        form.addRow("Data", drow)
        form.addRow("Alzata", self.lift)
        form.addRow("Carico (facoltativo)", self.load)
        self.error = QLabel("")
        self.error.setStyleSheet(f"color: {theme.tokens().ritardo}")
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        if entry is None:
            hint = QLabel(HINT)
            hint.setWordWrap(True)
            lay.addWidget(hint)
        lay.addLayout(form)
        lay.addWidget(self.error)
        lay.addWidget(buttons)
        if entry:
            self.athlete.setCurrentText(entry.athlete)
            self.lift.setCurrentText(entry.lift)
            self._set_day(entry.day)
            self.load.setValue(entry.load_kg or 0.0)
        elif video:
            self._guess_day(video)

    @staticmethod
    def _combo(items: list[str], default: str) -> QComboBox:
        c = QComboBox()
        c.setEditable(True)
        c.addItems(items)
        c.setCurrentText(default)
        return c

    def _set_day(self, d: date | None) -> None:
        self.no_day.setChecked(d is None)
        if d is not None:
            self.day.setDate(QDate(d.year, d.month, d.day))

    def _guess_day(self, video: str) -> None:
        """Data proposta: quella del file (di solito il giorno delle riprese)."""
        try:
            self._set_day(datetime.fromtimestamp(Path(video).stat().st_mtime).date())
        except OSError:
            pass

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Scegli il video", self.path.text(),
                                              "Video (*.mp4 *.mov *.m4v *.avi *.mkv *.mts);;Tutti i file (*)")
        if path:
            self.path.setText(path)
            self._guess_day(path)

    def _accept(self) -> None:
        if self._entry is None and not Path(self.path.text()).is_file():
            self.error.setText("Scegli un video che esiste.")
            return
        self.accept()

    def values(self) -> dict:
        d = self.day.date()
        return {"athlete": self.athlete.currentText().strip() or UNCATEGORIZED,
                "day": None if self.no_day.isChecked() else date(d.year(), d.month(), d.day()),
                "lift": self.lift.currentText().strip() or UNCATEGORIZED,
                "load_kg": self.load.value() or None}

    def source(self) -> str:
        return self.path.text()

    def move(self) -> bool:
        return self.move_file.isChecked()
