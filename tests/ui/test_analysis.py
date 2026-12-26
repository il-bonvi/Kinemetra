import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")
pytest.importorskip("pyqtgraph")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from kinemetra import workflow as wf
from kinemetra.pose.skeleton import INDEX, N_POINTS, add_derived
from kinemetra.ui.main_window import MainWindow

from conftest import needs_ffmpeg


class FakeDetector:
    def detect(self, frame):
        return np.array([[10, 5, 150, 115]], dtype=float)


class FakeBackend:
    """Squat sintetico a 160x120: il ginocchio avanza e rientra; lato destro vicino."""

    name = "fake"

    def __init__(self):
        self.i = 0

    def estimate(self, frame, box):
        d = 25 * (1 - np.cos(2 * np.pi * self.i / 50)) / 2
        self.i += 1
        pts = np.zeros((N_POINTS, 3), dtype=np.float32)
        for s, conf in (("l", 0.4), ("r", 0.9)):
            pts[INDEX[f"{s}_hip"], :2] = (80, 30 + d)
            pts[INDEX[f"{s}_knee"], :2] = (80 + d, 60)
            pts[INDEX[f"{s}_ankle"], :2] = (75, 100)
            pts[INDEX[f"{s}_shoulder"], :2] = (80, 10 + d)
            pts[INDEX[f"{s}_heel"], :2] = (70, 105)
            pts[INDEX[f"{s}_toe"], :2] = (95, 105)
            for n in ("hip", "knee", "ankle", "shoulder", "heel", "toe"):
                pts[INDEX[f"{s}_{n}"], 2] = conf
        pts[INDEX["nose"]] = (82, 5, 0.9)
        return add_derived(pts)


def _wait(win):
    win._worker.wait()
    QApplication.processEvents()


@pytest.fixture
def win():
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.analysis.detector, w.analysis.backend = FakeDetector(), FakeBackend()
    yield w
    w.player.close()
    app.processEvents()


def _open(win, path):
    win.open_path(str(path))
    _wait(win)


@needs_ffmpeg
def test_pick_analyze_and_reload(win, clip):
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    assert win.view.picking
    an._on_click(80, 60)
    assert not win.view.picking and an._click == (80, 60)
    an.analyze()
    _wait(win)
    assert an.result is not None and set(an.result.values) >= {"knee", "hip", "trunk"}
    assert not win.graph.isHidden() and win.analysis_panel.table.rowCount() == len(an.result.values)
    assert wf.has_analysis(win.working)
    win.player.seek(25)
    assert win.analysis_panel.table.item(0, 1).text().endswith("°")
    assert win.view._skeleton is not None
    # angoli: opzioni del pannello ricalcolano subito
    win.analysis_panel.preset.setCurrentText("deadlift")
    assert "knee" in an.result.values
    assert an.result.internal  # default: angolo interno
    win.analysis_panel.clinical.setChecked(True)
    assert not an.result.internal
    # ripartenza: l'analisi accanto al video si carica da sola
    w2 = MainWindow()
    try:
        w2.open_path(str(win.working))
        _wait(w2)
        assert w2.analysis.result is not None
    finally:
        w2.player.close()


@needs_ffmpeg
def test_analyze_without_athlete_asks_to_pick(win, clip):
    _open(win, clip)
    win.analysis.analyze()
    assert win._worker is None
    assert "scegli" in win.statusBar().currentMessage().lower()


@needs_ffmpeg
def test_csv_export(win, clip):
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.analyze()
    _wait(win)
    an.export_csv()
    csv = win.working.with_suffix(".angles.csv")
    assert csv.is_file() and csv.read_text().splitlines()[0].startswith("frame,time_s,knee")


@needs_ffmpeg
def test_angle_labels_follow_table_checks_and_toggle(win, clip):
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.analyze()
    _wait(win)
    win.player.seek(25)
    assert win.view._angles == []                  # all'apertura gli angoli sul video sono spenti
    win.analysis_panel.show_angles.setChecked(True)
    kinds = {lab.kind for lab in win.view._angles}
    assert {"joint", "segment", "lines"} <= kinds
    n = len(win.view._angles)
    win.analysis_panel.table.item(0, 0).setCheckState(Qt.CheckState.Unchecked)
    assert len(win.view._angles) == n - 1
    win.analysis_panel.show_angles.setChecked(False)
    assert win.view._angles == []


@needs_ffmpeg
def test_click_on_max_jumps_to_frame(win, clip):
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.analyze()
    _wait(win)
    t = win.analysis_panel.table
    row = next(r for r in range(t.rowCount()) if t.item(r, 0).text() == "knee")
    frame = t.item(row, 3).data(Qt.ItemDataRole.UserRole)
    win.player.seek(0)
    t.cellClicked.emit(row, 3)
    assert win.player.index == frame == int(an.result.values["knee"].argmax())


def test_worker_progress_carries_fraction():
    from kinemetra.ui.workers import Worker
    app = QApplication.instance() or QApplication([])
    got = []
    w = Worker(lambda report: (report("a"), report("b", 0.5)))
    w.progress.connect(lambda t, f: got.append((t, f)))
    w.run()  # sincrono: basta per i segnali diretti
    assert got == [("a", -1.0), ("b", 0.5)]


@needs_ffmpeg
def test_frame_change_does_not_redraw_graph(win, clip):
    """Regressione: set_current faceva ricostruire il grafico a ogni frame (riproduzione a scatti)."""
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.analyze()
    _wait(win)
    calls = []
    orig = an.graph.set_data
    an.graph.set_data = lambda *a, **k: (calls.append(1), orig(*a, **k))
    for i in range(5, 15):
        win.player.seek(i)
    assert calls == []
    # ...ma spuntare un angolo deve ridisegnarlo
    win.analysis_panel.table.item(0, 0).setCheckState(Qt.CheckState.Unchecked)
    assert calls


@needs_ffmpeg
def test_appearance_reaches_the_view_and_export_dialog(win, clip):
    _open(win, clip)
    ap = win.appearance
    assert win.view.style.side is None and win.view.style.parts == ap.style().parts
    ap.side.setCurrentIndex(ap.side.findData("near"))
    assert ap.style().side == "near"
    ap.parts["feet"].setChecked(False)
    ap.distal.setChecked(True)
    ap.palette.setCurrentText("Freddo")
    ap.angles.scale.setValue(1.5)
    st = win.view.style
    assert "feet" not in st.parts and st.hide_distal_uncertain and st.palette == "Freddo"
    assert st.angle_scale == 1.5
    from kinemetra.ui.export_dialog import ExportDialog
    opt = ExportDialog(False).options(None, None)
    assert opt.start == 0 and opt.end is None and opt.slow == 1.0


@needs_ffmpeg
def test_view_modes_and_click_mapping(win, clip):
    _open(win, clip)
    v = win.view
    left, right = v._rects()
    assert left == right                             # video: un solo riquadro
    win.transport.cycle_view()                       # solo scheletro
    assert v.view_mode == "black"
    win.transport.cycle_view()                       # affiancati
    assert v.view_mode == "side"
    left, right = v._rects()
    assert left.right() <= right.left() + 1 and left.width() < v.width() / 2 + 1
    # in affiancato il clic vale su entrambi i riquadri (stesso punto del video)
    got = []
    v.image_clicked.connect(lambda x, y: got.append((round(x), round(y))))
    v.picking = True
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtCore import QEvent

    def click(pt):
        v.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, pt, pt, Qt.MouseButton.LeftButton,
                                      Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))

    click(QPointF(left.center()))
    click(QPointF(right.center()))
    assert got[0] == got[1] and abs(got[0][0] - v._w / 2) <= 1
    v.picking = False
    # la riproduzione parte con tutte le velocita'
    from kinemetra.ui.transport import SPEEDS
    assert max(SPEEDS) == 2.0 and 1.15 in SPEEDS


@needs_ffmpeg
def test_angles_follow_hidden_parts_and_far_side_ranges_and_persistence(win, clip):
    import json

    from kinemetra.ui.appearance_link import look_path

    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.analyze()
    _wait(win)
    ap = win.appearance
    names = {k for k in an.result.values}
    assert "ankle" in names and any(lab.text for lab in an.labels_at(10))
    n_all = len(an.labels_at(10))
    ap.parts["feet"].setChecked(False)                       # niente piedi -> niente angolo alla caviglia
    n_nofeet = len(an.labels_at(10))
    assert n_nofeet < n_all
    ap.follow.setChecked(False)
    assert len(an.labels_at(10)) == n_all
    ap.follow.setChecked(True)
    # lato lontano solo negli intervalli: gli angoli (se calcolati per entrambi i lati) seguono
    ap.side.setCurrentIndex(ap.side.findData("ranges"))
    win.mark_in, win.mark_out = 10, 20
    ap.add_range_requested.emit()
    assert ap.ranges == [(10, 20)] and not ap.range_box.isHidden()
    assert an.style_at(15).side is None and an.style_at(5).side == an.analysis.proc.side
    # il look si salva accanto al video e si ripristina
    saved = json.loads(look_path(win.working).read_text())
    assert saved["far_ranges"] == [[10, 20]] and "feet" not in saved["parts"]
    ap.set_style(type(ap.style())())                         # azzera i controlli (risalva i default)
    assert ap.ranges == []
    look_path(win.working).write_text(json.dumps(saved))     # ripristina il file di quel video
    _open(win, clip)
    assert ap.ranges == [(10, 20)] and not ap.parts["feet"].isChecked()


@needs_ffmpeg
def test_angle_color_override_and_points_take_angle_color(win, clip):
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.analyze()
    _wait(win)
    ap = win.appearance
    assert "knee" in ap.lists._angles                      # elenco colori angoli riempito dall'analisi
    auto = {lab.text: lab.color for lab in an.labels_at(10)}
    ap.lists._set(ap.lists.angle_over, "knee", "#123456")  # scelta dall'utente
    assert any(lab.color == "#123456" for lab in an.labels_at(10))
    st = an.style_at(10)
    assert st.point_mode == "angle" and ("#123456" in [c for _, c in st.vertex_colors])
    assert auto                                             # c'erano angoli da colorare


def test_hiding_one_angle_value_keeps_skeleton_and_others(win, clip):
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.analyze()
    _wait(win)
    ap = win.appearance
    before = len(an.labels_at(10))
    ap.lists._shows["knee"].setChecked(False)               # solo il valore del ginocchio
    st = an.style_at(10)
    assert "knee" in st.hidden_angles and st.parts == ap.style().parts
    after = an.labels_at(10)
    assert len(after) == before - 1
    ap.lists._show_all()
    assert len(an.labels_at(10)) == before


@needs_ffmpeg
def test_other_model_redoes_pose_without_new_click(win, clip, monkeypatch):
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.analyze()
    _wait(win)                                   # cache fatta col modello "fake"
    modes = []
    monkeypatch.setattr(wf, "run_pose", lambda video, info, *, mode, backend, progress: modes.append(mode))
    an.backend = None                            # backend reale: conta il modello scelto
    panel = win.analysis_panel
    panel.model.setCurrentIndex(panel.model.findData("performance"))
    an.analyze()
    _wait(win)
    assert modes == ["performance"]              # niente clic: usa il tracking salvato
