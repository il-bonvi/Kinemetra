"""Scheda Correggi: sposta i punti sul video, segna i nascosti, conferma i frame, interpola."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QLabel, QListWidgetItem,
                               QPushButton, QVBoxLayout, QWidget)

from kinemetra.ui.kit import FlowLayout, HintList, Section

_PART = {"shoulder": "spalla", "elbow": "gomito", "wrist": "polso", "hip": "anca", "knee": "ginocchio",
         "ankle": "caviglia", "heel": "tallone", "toe": "punta del piede"}


def point_label(name: str) -> str:
    """Es. "l_ankle" -> "caviglia sinistra"."""
    if name == "nose":
        return "naso"
    return f"{_PART.get(name[2:], name[2:])} {'sinistra' if name[0] == 'l' else 'destra'}"


class CorrectPanel(QWidget):
    _on = False
    _ab: tuple = (None, None)
    edit_toggled = Signal(bool)
    confirm_requested = Signal()
    restore_frame_requested = Signal()
    restore_point_requested = Signal()
    occluded_toggled = Signal(bool)
    interpolate_requested = Signal()
    mark_requested = Signal(str)         # "A" / "B": segna il frame corrente
    confirm_range_requested = Signal()
    confirm_pending_requested = Signal()
    fill_requested = Signal(str)         # "A" / "B": tutti i frame come in A / in B
    undo_requested = Signal()
    redo_requested = Signal()
    neighbor_requested = Signal(int)     # -1 / +1: frame rivisto precedente / successivo
    frame_requested = Signal(int)        # vai a questo frame (clic nell'elenco)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        self.edit = QCheckBox("Modifica i punti sul video  [E]")
        self.edit.toggled.connect(self.edit_toggled)
        lay.addWidget(self.edit)
        hint = QLabel("Trascina un punto per correggerlo. Più punti: Ctrl+clic, o trascina un riquadro. Rotella: zoom · tasto centrale o destro: "
                      "sposta il video. «Mostra i punti» (scheda Aspetto) deve essere attivo.")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        frame = Section("Frame corrente")
        fl = frame.body_layout
        self.status = QLabel("—")
        self.status.setWordWrap(True)
        fl.addWidget(self.status)
        row = FlowLayout(gap=6, equal=True)
        self.confirm = self._button("Conferma frame  [C]", self.confirm_requested,
                                    "Hai rivisto tutti i punti di questo frame: servirà per addestrare il modello")
        self.restore_frame = self._button("Ripristina frame  [Maiusc+R]", self.restore_frame_requested,
                                          "Toglie le correzioni di questo frame e torna ai punti del modello")
        row.addWidget(self.confirm)
        row.addWidget(self.restore_frame)
        fl.addLayout(row)
        lay.addWidget(frame)

        point = Section("Punti scelti")
        pl = point.body_layout
        self.point = QLabel("Nessuno: clicca un punto sul video.")
        self.point.setWordWrap(True)
        pl.addWidget(self.point)
        self.occluded = QCheckBox("Nascosto (lo metto a stima)  [N]")
        self.occluded.setToolTip("Il punto non si vede davvero (es. piede dietro il disco): "
                                 "per l'addestramento vale «non visibile»")
        self.occluded.clicked.connect(self.occluded_toggled)
        pl.addWidget(self.occluded)
        row2 = FlowLayout(gap=6, equal=True)
        self.restore_point = self._button("Ripristina punto  [R]", self.restore_point_requested,
                                          "Torna alla posizione del modello")
        self.interpolate = self._button("Interpola dal frame precedente  [P]", self.interpolate_requested,
                                        "Riempie i frame tra l'ultimo frame corretto di questo punto e quello "
                                        "corrente (sposta prima il punto anche qui)")
        row2.addWidget(self.restore_point)
        row2.addWidget(self.interpolate)
        pl.addLayout(row2)
        lay.addWidget(point)

        span = Section("Stessi punti su un intervallo (A–B)", opened=False)
        sl = span.body_layout
        self.ends = QLabel("")
        self.ends.setWordWrap(True)
        sl.addWidget(self.ends)
        how = QLabel("1. Scegli uno o più punti sul video.\n2. Su un frame premi Segna A, su un altro Segna B.\n"
                     "3. Scegli se restano come in A o come in B.")
        how.setWordWrap(True)
        sl.addWidget(how)
        self.mark_a = self._pair("Segna A  [A]", "A", self.mark_requested, "Il frame corrente è un estremo")
        self.mark_b = self._pair("Segna B  [B]", "B", self.mark_requested, "Il frame corrente è l'altro estremo")
        self.fill_a = self._pair("Tutti come in A  [Maiusc+A]", "A", self.fill_requested,
                                 "Tutti i frame da A a B avranno i punti scelti dove sono in A")
        self.fill_b = self._pair("Tutti come in B  [Maiusc+B]", "B", self.fill_requested,
                                 "Tutti i frame da A a B avranno i punti scelti dove sono in B")
        self.confirm_ab = self._button("Conferma da A a B  [Ctrl+Invio]", self.confirm_range_requested,
                                       "Segna come rivisti tutti i frame dell'intervallo, anche dove non hai "
                                       "corretto nulla (i punti del modello vanno bene)")
        for pair in ((self.mark_a, self.mark_b), (self.fill_a, self.fill_b)):
            r = FlowLayout(gap=6, equal=True)
            for w in pair:
                r.addWidget(w)
            sl.addLayout(r)
        sl.addWidget(self.confirm_ab)
        lay.addWidget(span)
        self.set_ends(None, None)

        row3 = FlowLayout(gap=6, equal=True)
        self.undo = self._button("Annulla  [Ctrl+Z]", self.undo_requested, "")
        self.redo = self._button("Ripeti  [Ctrl+Y]", self.redo_requested, "")
        row3.addWidget(self.undo)
        row3.addWidget(self.redo)
        lay.addLayout(row3)
        reviewed = Section("Frame rivisti")
        rl = reviewed.body_layout
        nav = FlowLayout(gap=6, equal=True)
        self.prev = self._button("◀ Precedente  [Ctrl+←]", None, "Salta al frame rivisto prima di questo")
        self.prev.clicked.connect(lambda _=False: self.neighbor_requested.emit(-1))
        self.next = self._button("Successivo ▶  [Ctrl+→]", None, "Salta al frame rivisto dopo questo")
        self.next.clicked.connect(lambda _=False: self.neighbor_requested.emit(1))
        nav.addWidget(self.prev)
        nav.addWidget(self.next)
        rl.addLayout(nav)
        self.frames = HintList("Nessun frame rivisto.\nAttiva «Modifica i punti» e trascina un punto.")
        self.frames.setMinimumHeight(150)
        self.frames.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.frames.itemClicked.connect(lambda it: self.frame_requested.emit(it.data(Qt.ItemDataRole.UserRole)))
        self.confirm_pending = self._button("Conferma i da confermare  [Ctrl+Maiusc+Invio]", self.confirm_pending_requested,
                                            "Conferma in un colpo tutti i frame corretti dell'elenco")
        rl.addWidget(self.confirm_pending)
        rl.addWidget(self.frames)
        lay.addWidget(reviewed)
        lay.removeWidget(reviewed)                  # i frame da rivedere sono il contenuto principale: in alto
        lay.insertWidget(2, reviewed)
        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        lay.addWidget(self.summary)
        lay.addStretch(1)
        self.set_enabled(False)

    def _pair(self, text: str, which: str, signal: Signal, tip: str) -> QPushButton:
        b = self._button(text, None, tip)
        b.clicked.connect(lambda _=False: signal.emit(which))
        return b

    def set_ends(self, a: int | None, b: int | None) -> None:
        """Mostra gli estremi (numeri di frame da 1) e abilita «Tutti come…» solo con A e B."""
        self._ab = (a, b)
        self.ends.setText(f"A: {'frame ' + str(a) if a else '—'}   ·   B: {'frame ' + str(b) if b else '—'}")
        for w in (self.fill_a, self.fill_b, self.confirm_ab):
            w.setEnabled(bool(a and b) and self._on)

    @staticmethod
    def _button(text: str, signal: Signal | None, tip: str) -> QPushButton:
        b = QPushButton(text)
        b.setToolTip(tip)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)             # le frecce restano per i frame
        if signal is not None:
            b.clicked.connect(lambda _=False: signal.emit())
        return b

    # --- stato mostrato ----------------------------------------------------------------
    def set_enabled(self, on: bool) -> None:
        self._on = on
        for w in (self.edit, self.confirm, self.restore_frame, self.restore_point, self.interpolate,
                  self.mark_a, self.mark_b, self.confirm_pending,
                  self.occluded, self.undo, self.redo, self.prev, self.next, self.frames):
            w.setEnabled(on)
        self.set_ends(*self._ab)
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

    def set_point(self, labels: list[str], occluded: bool = False, corrected: bool = False) -> None:
        if not labels:
            text = "Nessuno: clicca un punto sul video."
        elif len(labels) == 1:
            text = labels[0][0].upper() + labels[0][1:] + (" — corretto." if corrected else " — del modello.")
        else:
            text = f"{len(labels)} punti: {', '.join(labels)}."
        self.point.setText(text)
        self.occluded.blockSignals(True)
        self.occluded.setChecked(occluded)
        self.occluded.blockSignals(False)
        self.occluded.setEnabled(bool(labels))
        self.restore_point.setEnabled(corrected)
        self.interpolate.setEnabled(corrected)

    def set_history(self, can_undo: bool, can_redo: bool) -> None:
        self.undo.setEnabled(can_undo)
        self.redo.setEnabled(can_redo)

    def set_frames(self, rows: list[tuple[int, str, int]], current: int) -> None:
        """Elenco dei frame con qualcosa di registrato: (frame, "confirmed"|"corrected"|"auto", n punti)."""
        self.frames.clear()
        names = {"confirmed": "confermato", "corrected": "da confermare", "auto": "rivisto"}
        colors = {"confirmed": QColor(40, 150, 80), "corrected": QColor(220, 130, 20), "auto": QColor(120, 120, 120)}
        for f, status, n in rows:
            item = QListWidgetItem(f"Frame {f + 1} · {names[status]} · {n} {'punto' if n == 1 else 'punti'}")
            item.setForeground(colors[status])
            item.setData(Qt.ItemDataRole.UserRole, f)
            self.frames.addItem(item)
            if f == current:
                self.frames.setCurrentItem(item)

    def set_summary(self, text: str) -> None:
        self.summary.setText(text)
