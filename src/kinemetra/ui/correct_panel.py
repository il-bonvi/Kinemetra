"""Scheda Correggi: sposta i punti sul video, segna i nascosti, conferma i frame, interpola."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

_PART = {"shoulder": "spalla", "elbow": "gomito", "wrist": "polso", "hip": "anca", "knee": "ginocchio",
         "ankle": "caviglia", "heel": "tallone", "toe": "punta del piede"}


def point_label(name: str) -> str:
    """Es. "l_ankle" -> "caviglia sinistra"."""
    if name == "nose":
        return "naso"
    return f"{_PART.get(name[2:], name[2:])} {'sinistra' if name[0] == 'l' else 'destra'}"


class CorrectPanel(QWidget):
    edit_toggled = Signal(bool)
    confirm_requested = Signal()
    restore_frame_requested = Signal()
    restore_point_requested = Signal()
    occluded_toggled = Signal(bool)
    interpolate_requested = Signal()
    undo_requested = Signal()
    redo_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        self.edit = QCheckBox("Modifica i punti sul video  [E]")
        self.edit.toggled.connect(self.edit_toggled)
        lay.addWidget(self.edit)
        hint = QLabel("Trascina un punto per correggerlo. Rotella: zoom · tasto centrale o destro: "
                      "sposta il video. «Mostra i punti» (scheda Aspetto) deve essere attivo.")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        frame = QGroupBox("Frame corrente")
        fl = QVBoxLayout(frame)
        self.status = QLabel("—")
        self.status.setWordWrap(True)
        fl.addWidget(self.status)
        row = QHBoxLayout()
        self.confirm = self._button("Conferma frame  [C]", self.confirm_requested,
                                    "Hai rivisto tutti i punti di questo frame: servirà per addestrare il modello")
        self.restore_frame = self._button("Ripristina frame  [Maiusc+R]", self.restore_frame_requested,
                                          "Toglie le correzioni di questo frame e torna ai punti del modello")
        row.addWidget(self.confirm)
        row.addWidget(self.restore_frame)
        fl.addLayout(row)
        lay.addWidget(frame)

        point = QGroupBox("Punto scelto")
        pl = QVBoxLayout(point)
        self.point = QLabel("Nessuno: clicca un punto sul video.")
        self.point.setWordWrap(True)
        pl.addWidget(self.point)
        self.occluded = QCheckBox("Nascosto (lo metto a stima)  [N]")
        self.occluded.setToolTip("Il punto non si vede davvero (es. piede dietro il disco): "
                                 "per l'addestramento vale «non visibile»")
        self.occluded.clicked.connect(self.occluded_toggled)
        pl.addWidget(self.occluded)
        row2 = QHBoxLayout()
        self.restore_point = self._button("Ripristina punto  [R]", self.restore_point_requested,
                                          "Torna alla posizione del modello")
        self.interpolate = self._button("Interpola dal frame precedente  [P]", self.interpolate_requested,
                                        "Riempie i frame tra l'ultimo frame corretto di questo punto e quello "
                                        "corrente (sposta prima il punto anche qui)")
        row2.addWidget(self.restore_point)
        row2.addWidget(self.interpolate)
        pl.addLayout(row2)
        lay.addWidget(point)

        row3 = QHBoxLayout()
        self.undo = self._button("Annulla  [Ctrl+Z]", self.undo_requested, "")
        self.redo = self._button("Ripeti  [Ctrl+Y]", self.redo_requested, "")
        row3.addWidget(self.undo)
        row3.addWidget(self.redo)
        lay.addLayout(row3)
        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        lay.addWidget(self.summary)
        lay.addStretch(1)
        self.set_enabled(False)

    @staticmethod
    def _button(text: str, signal: Signal, tip: str) -> QPushButton:
        b = QPushButton(text)
        b.setToolTip(tip)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)             # le frecce restano per i frame
        b.clicked.connect(lambda _=False: signal.emit())
        return b

    # --- stato mostrato ----------------------------------------------------------------
    def set_enabled(self, on: bool) -> None:
        for w in (self.edit, self.confirm, self.restore_frame, self.restore_point, self.interpolate,
                  self.occluded, self.undo, self.redo):
            w.setEnabled(on)
        if not on:
            self.status.setText("Serve un'analisi: scegli l'atleta e premi Analizza.")
            self.set_editing(False)

    def set_editing(self, on: bool) -> None:
        self.edit.blockSignals(True)
        self.edit.setChecked(on)
        self.edit.blockSignals(False)

    def set_frame(self, status: str, n_points: int, confirmed: bool) -> None:
        n = f"{n_points} punto" if n_points == 1 else f"{n_points} punti"
        text = {"auto": "Non rivisto: punti del modello.",
                "corrected": f"Corretto ({n}), da confermare.",
                "confirmed": "Confermato" + (f" ({n} corretti)." if n_points else ", nessuna correzione.")}
        self.status.setText(text[status])
        self.confirm.setText("Togli conferma  [C]" if confirmed else "Conferma frame  [C]")
        self.restore_frame.setEnabled(status != "auto")

    def set_point(self, label: str | None, occluded: bool = False, corrected: bool = False) -> None:
        self.point.setText(label[0].upper() + label[1:] + (" — corretto." if corrected else " — del modello.")
                           if label else "Nessuno: clicca un punto sul video.")
        self.occluded.blockSignals(True)
        self.occluded.setChecked(occluded)
        self.occluded.blockSignals(False)
        self.occluded.setEnabled(label is not None)
        self.restore_point.setEnabled(label is not None and corrected)
        self.interpolate.setEnabled(label is not None and corrected)

    def set_history(self, can_undo: bool, can_redo: bool) -> None:
        self.undo.setEnabled(can_undo)
        self.redo.setEnabled(can_redo)

    def set_summary(self, text: str) -> None:
        self.summary.setText(text)
