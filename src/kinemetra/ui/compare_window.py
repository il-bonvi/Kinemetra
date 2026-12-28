"""Finestra Confronto: due alzate dello stesso esercizio affiancate e sovrapposte."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
                               QSpinBox, QSplitter, QVBoxLayout, QWidget)

from kinemetra import workflow as wf
from kinemetra.ui.kit import Button
from kinemetra.angles import load_preset
from kinemetra.compare import (Lift, align, auto_keyframes, compare_metrics, load_lift,
                               write_comparison_csv)
from kinemetra.ingest import ingest
from kinemetra.ui.compare_plot import COLOR_A, COLOR_B, ComparePlot
from kinemetra.ui.compare_table import CompareTable
from kinemetra.ui.lift_pane import LiftPane
from kinemetra.ui.workers import Worker

MODES = [("Per punti chiave", "keys"), ("Lineare (inizio-fine)", "linear"), ("Tempo reale", "real")]
QUANTITIES = [("Angolo (°)", "angle"), ("Velocità angolare (°/s)", "vel"),
              ("Velocità normalizzata (°/% alzata)", "norm")]
POLARITIES = [("Minimo", "min"), ("Massimo", "max"), ("Entrambi", "both")]


class CompareWindow(QMainWindow):
    def __init__(self, params: dict, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Kinemetra — Confronto di due alzate")
        self.resize(1320, 900)
        self.params = params
        self.gate = None          # come nella finestra principale: gate(path, then)
        self.preset = load_preset(params["preset"])
        self.aligned = None
        self._worker: Worker | None = None
        self.pa, self.pb = LiftPane("A", "#4ea8ff"), LiftPane("B", "#ffa94d")
        self.active = self.pa
        self.pa.set_active(True)
        for p in (self.pa, self.pb):
            p.activated.connect(self._activate)
            p.changed.connect(self.refresh)
            p.open_requested.connect(self.open_into)
            p.message.connect(self.statusBar().showMessage)

        self.mode = self._combo(MODES)
        self.quantity = self._combo(QUANTITIES)
        self.angle = QComboBox()
        self.auto_angle = QComboBox()
        self.polarity = self._combo(POLARITIES)
        self.n_keys = QSpinBox()
        self.n_keys.setRange(1, 6)
        find = Button("Trova punti chiave", "primary",
                      tip="Propone i punti chiave dai minimi/massimi dell'angolo scelto, in entrambe le alzate")
        find.clicked.connect(self.auto_keys)
        clear = Button("Cancella punti chiave", "ghost")
        clear.clicked.connect(self.clear_keys)
        csv_btn = Button("Esporta CSV", "secondary")
        csv_btn.clicked.connect(self.export_csv)
        row1, row2 = QHBoxLayout(), QHBoxLayout()
        for label, w in (("Allineamento", self.mode), ("Grandezza", self.quantity), ("Angolo", self.angle)):
            row1.addWidget(QLabel(label))
            row1.addWidget(w)
        row1.addStretch(1)
        row1.addWidget(csv_btn)
        for label, w in (("Punti chiave da", self.auto_angle), ("Estremo", self.polarity), ("Quanti", self.n_keys)):
            row2.addWidget(QLabel(label))
            row2.addWidget(w)
        row2.addWidget(find)
        row2.addWidget(clear)
        row2.addStretch(1)
        self.status = QLabel()
        self.status.setObjectName("Warn")
        self.plot, self.table = ComparePlot(), CompareTable()
        top = QSplitter(Qt.Orientation.Horizontal)
        top.addWidget(self.pa)
        top.addWidget(self.pb)
        bottom = QSplitter(Qt.Orientation.Horizontal)
        bottom.addWidget(self.plot)
        bottom.addWidget(self.table)
        self.table.setMinimumWidth(380)
        bottom.setStretchFactor(0, 3)
        bottom.setStretchFactor(1, 2)
        bottom.setSizes([860, 460])
        root = QVBoxLayout()
        root.addWidget(top, 3)
        root.addLayout(row1)
        root.addLayout(row2)
        root.addWidget(self.status)
        root.addWidget(bottom, 2)
        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)
        for w in (self.mode, self.quantity, self.angle):
            w.currentIndexChanged.connect(lambda _=0: self.refresh())
        self._shortcuts()
        self.statusBar().showMessage("Carica le due alzate (Apri video…). I, O e K agiscono sul pannello attivo.")

    @staticmethod
    def _combo(options) -> QComboBox:
        c = QComboBox()
        for text, data in options:
            c.addItem(text, data)
        return c

    def _shortcuts(self) -> None:
        def act(keys, fn):
            a = QAction(self)
            a.setShortcuts([QKeySequence(k) for k in keys])
            a.triggered.connect(lambda _=False: fn())
            self.addAction(a)

        pl = lambda: self.active.player  # noqa: E731
        act(["Space"], lambda: pl().toggle())
        act(["Left"], lambda: pl().step(-1))
        act(["Right"], lambda: pl().step(1))
        act(["Shift+Left"], lambda: pl().step(-10))
        act(["Shift+Right"], lambda: pl().step(10))
        act(["Home"], lambda: (pl().pause(), pl().seek(0)))
        act(["End"], lambda: (pl().pause(), pl().seek(pl().n_frames - 1)))
        act(["I"], lambda: self.active.set_in())
        act(["O"], lambda: self.active.set_out())
        act(["K"], lambda: self.active.add_key())
        act(["Shift+K"], lambda: self.active.remove_key())
        act(["Tab"], lambda: self._activate(self.pb if self.active is self.pa else self.pa))

    def _activate(self, pane: LiftPane) -> None:
        self.active = pane
        self.pa.set_active(pane is self.pa)
        self.pb.set_active(pane is self.pb)

    # --- caricamento -------------------------------------------------------------------
    def set_lift(self, pane: LiftPane, lift: Lift, working: Path, fps: float, n_frames: int) -> None:
        pane.set_lift(lift, working, fps, n_frames)
        self.refresh()

    def open_into(self, pane: LiftPane) -> None:
        if self._worker:
            return
        cfg = QSettings("Kinemetra", "Kinemetra")
        path, _ = QFileDialog.getOpenFileName(self, f"Apri la alzata {pane.tag}", str(cfg.value("catalog_root", cfg.value("last_dir", ""))),
                                              "Video (*.mp4 *.mov *.m4v *.avi *.mkv *.mts);;Tutti i file (*)")
        if path:
            cfg.setValue("last_dir", str(Path(path).parent))
            self.load_video(pane, path)

    def load_video(self, pane: LiftPane, path: str) -> None:
        if self.gate is not None:
            self.gate(path, lambda resolved: self._load_resolved(pane, resolved))
        else:
            self._load_resolved(pane, path)

    def _load_resolved(self, pane: LiftPane, path: str) -> None:
        p = self.params

        def job(report):
            report(f"Carico {Path(path).name}…")
            res = ingest(path)
            if not wf.has_analysis(res.path):
                raise ValueError("Questo video non ha ancora un'analisi: aprilo nella finestra principale "
                                 "e premi Analizza.")
            lift = load_lift(res.path, (res.output.width, res.output.height), self.preset,
                             label=Path(path).stem, side=p["side"], facing=None, internal=p["internal"],
                             cutoff_hz=p["cutoff"], filter_on=p["filter_on"])
            return pane, lift, Path(res.path), res.output

        w = Worker(job, self)
        self._worker = w
        w.progress.connect(lambda text, _f: self.statusBar().showMessage(text))
        w.done.connect(lambda r: (self._finish(), self.set_lift(r[0], r[1], r[2], r[3].fps, r[3].n_frames)))
        w.failed.connect(lambda msg: (self._finish(), QMessageBox.warning(self, "Kinemetra", msg)))
        w.start()

    def _finish(self) -> None:
        w, self._worker = self._worker, None
        if w:
            w.wait()
            w.deleteLater()
        self.statusBar().clearMessage()

    # --- punti chiave ------------------------------------------------------------------
    def auto_keys(self) -> None:
        lifts = [p.lift for p in (self.pa, self.pb) if p.lift]
        if not lifts:
            return
        key = self.auto_angle.currentText()
        found = []
        for p in (self.pa, self.pb):
            if p.lift and key in p.lift.values:
                ks = auto_keyframes(p.lift.values[key], p.lift.start, p.lift.end,
                                    polarity=self.polarity.currentData(), n=self.n_keys.value())
                p.lift.keys = ks
                p._refresh()
                found.append(len(ks))
        self.refresh()
        if len(set(found)) > 1 or 0 in found:
            self.statusBar().showMessage(f"Punti chiave trovati: {found}. Correggili a mano (K / Maiusc+K) "
                                         "o cambia estremo e numero.")

    def clear_keys(self) -> None:
        for p in (self.pa, self.pb):
            if p.lift:
                p.lift.keys = []
                p._refresh()
        self.refresh()

    # --- grafico e metriche ------------------------------------------------------------
    def _fill_combos(self) -> None:
        keys = [k for k in (self.pa.lift.values if self.pa.lift else {})
                if not self.pb.lift or k in self.pb.lift.values]
        for combo in (self.angle, self.auto_angle):
            if [combo.itemText(i) for i in range(combo.count())] != keys:
                cur = combo.currentText()
                combo.blockSignals(True)
                combo.clear()
                combo.addItems(keys)
                if cur in keys:
                    combo.setCurrentText(cur)
                elif combo is self.auto_angle and "knee" in keys:
                    combo.setCurrentText("knee")
                combo.blockSignals(False)

    def refresh(self) -> None:
        a, b = self.pa.lift, self.pb.lift
        self._fill_combos()
        self.table.set_labels(a.label if a else "A", b.label if b else "B")
        self.aligned = None
        self.status.setText("")
        if not (a and b):
            self.table.set_rows([])
            self.plot.clear_curves()
            return
        self.table.set_rows(compare_metrics(a, b))
        try:
            al = align(a, b, self.mode.currentData())
        except ValueError as exc:
            self.status.setText(str(exc))
            self.plot.clear_curves()
            return
        self.aligned = al
        k, q = self.angle.currentText(), self.quantity.currentData()
        if k not in al.a:
            return
        if q == "angle":
            ya, yb, ylabel = al.a[k], al.b[k], f"{k} (°)"
        else:
            norm = q == "norm" and al.mode != "real"
            ya, yb = (al.velocity(c, v, norm) for c, v in ((al.a[k], al.va[k]), (al.b[k], al.vb[k])))
            ylabel = f"{k}: " + ("velocità normalizzata (°/% alzata)" if norm else "velocità angolare (°/s)")
        self.plot.set_curves(al.x, [(ya, al.unreliable_a[k], COLOR_A, a.label),
                                    (yb, al.unreliable_b[k], COLOR_B, b.label)],
                             al.xlabel, ylabel, al.bounds, al.mode == "keys")

    def export_csv(self) -> None:
        if self.aligned is None or not (self.pa.path and self.pb.path):
            self.statusBar().showMessage("Carica due alzate allineabili prima di esportare.")
            return
        la, lb = self.pa.lift.label, self.pb.lift.label
        out = self.pa.path.with_name(f"{self.pa.path.stem}_vs_{self.pb.path.stem}.compare.csv")
        write_comparison_csv(out, self.aligned, la, lb)
        self.statusBar().showMessage(f"CSV salvato: {out}")

    def closeEvent(self, event) -> None:
        if self._worker and self._worker.isRunning():
            event.ignore()
            return
        for p in (self.pa, self.pb):
            p.close_video()
        super().closeEvent(event)


def lift_from_analysis(ctrl, label: str, start: int | None, end: int | None) -> tuple[Lift, Path, float, int]:
    """Alzata A dall'analisi gia' aperta nella finestra principale (con i suoi marcatori)."""
    a, r = ctrl.analysis, ctrl.result
    n = a.n_frames
    lift = Lift(label, a.meta.fps, r.values, r.unreliable, 0 if start is None else start,
                n - 1 if end is None else end, [], a.proc.points[:, :, :2].copy(), a.proc.unreliable.copy(),
                a.proc.side, a.proc.facing)
    return lift, ctrl.video, ctrl.info.fps, ctrl.info.n_frames


def open_from_main(win) -> None:
    """Apre il confronto con il video della finestra principale come alzata A (intervallo I/O)."""
    ctrl = win.analysis
    if ctrl.result is None or ctrl.video is None:
        win.statusBar().showMessage("Per confrontare serve prima l'analisi di questo video.")
        return
    cw = CompareWindow(win.analysis_panel.params(), win)
    cw.gate = win.gate
    a_lift, path, fps, n = lift_from_analysis(ctrl, ctrl.video.name.removesuffix(".kinemetra.mp4"),
                                              win.mark_in, win.mark_out)
    cw.set_lift(cw.pa, a_lift, path, fps, n)
    cw.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    cw.show()
    win._compare = cw
