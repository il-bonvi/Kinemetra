import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")
pytest.importorskip("pyqtgraph")

from conftest import needs_ffmpeg
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from test_analysis import _open, _wait, win  # noqa: F401  (win è una fixture)

from kinemetra.pose.skeleton import INDEX
from kinemetra.superpose import size_ratio
from kinemetra.ui import key_names
from kinemetra.ui.duel_keys import apply_found
from kinemetra.ui.duel_videos import free_rep


def _load_done(room):
    while room.loader.busy:
        room.loader.wait()
        QApplication.processEvents()


def _check_difference(room):
    """Grafico B − A: clic sul grafico porta li', e vicino al massimo va esattamente sul massimo."""
    graphs = room.graphs
    before = graphs.quantity.currentData()
    graphs.quantity.setCurrentIndex(graphs.quantity.findData("diff"))
    assert graphs.plots
    plot = next(iter(graphs.plots.values()))
    end = room._aligned[0].x[-1]
    plot.click_at(end)
    assert room.clock.step == room.clock.n - 1
    plot.click_at(-end)                                   # fuori dall'asse: resta all'inizio
    assert room.clock.step == 0
    if plot.peaks:
        plot.click_at(plot.peaks[0] + 2 * plot.getViewBox().viewPixelSize()[0])
        assert room.clock.step == round(plot.peaks[0] / end * (room.clock.n - 1))
    graphs.quantity.setCurrentIndex(graphs.quantity.findData(before))
    assert not plot.peaks
    room.clock.seek(0)


def test_rep_libera():
    assert free_rep(3, set()) == 0 and free_rep(3, {0}) == 1 and free_rep(3, {1}) == 0
    assert free_rep(2, {0, 1}) == 0 and free_rep(0, set()) is None and free_rep(3, {None, 0, 1}) == 2


def _check_many(room):
    """Terzo video: colonna in piu' nelle metriche, curve, riferimento cambiabile, sovrapposti a scelta."""
    a, b = room.slots
    room.add_video()
    c = room.slots[2]
    assert c.tag == "C" and c.lift() is None and not c.remove.isHidden() and c.color != b.color
    assert {a.rep, b.rep} == {0, 1}
    room.load(c, str(a.source))                                  # rep tutte prese: la prima
    _load_done(room)
    assert c.rep == 0
    b.select_rep(None)                                           # B libera la rep 1, C la riprende
    c.show_picker()
    room.load(c, str(a.source))
    _load_done(room)
    assert c.rep == (0 if a.rep == 1 else 1)
    b.select_rep(0)
    assert [s.tag for s, _ in room.compared] == ["A", "B", "C"] and len(room._aligned) == 2
    assert all(f is not None for f in room.current_frames()) and c.view._frame is not None
    table = room.graphs.metrics.table
    assert table.columnCount() == 4 and table.horizontalHeaderItem(3).text() == "C"
    assert "(" in table.item(0, 2).text()                        # differenza accanto al valore
    plot = next(iter(room.graphs.plots.values()))
    assert len(plot._items) >= 6                                  # tre curve (piena e tenue)
    combo = room.graphs.quantity
    combo.setCurrentIndex(combo.findData("diff"))
    assert combo.currentText() == "Differenza da A (°)"
    assert len(next(iter(room.graphs.plots.values())).peaks) == 2
    combo.setCurrentIndex(combo.findData("angle"))
    c.tag_btn.click()                                            # C diventa il riferimento
    assert room.ref is c and room.compared[0][0] is c and c.tag_btn.text() == "C · rif."
    a.tag_btn.click()
    room.over_chip.setChecked(True)
    assert len(room.canvas.poses) == 3 and not c.layer.isHidden()
    b.layer.setChecked(False)
    assert len(room.canvas.poses) == 2 and room.drawn == [a, c]
    b.layer.setChecked(True)
    room.size.chip.setChecked(True)
    assert not room.size.target.isHidden() and room.size.target.count() == 2
    room.size.chip.setChecked(False)
    assert room.size.of(b) == 1.0 == room.size.of(c)
    room.side_chip.setChecked(True)
    room.add_video()
    assert room.slots[3].tag == "D"
    c.remove.click()                                             # tolto C, D diventa C
    assert [s.tag for s in room.slots] == ["A", "B", "C"] and len(room.compared) == 2
    room.slots[2].remove.click()
    assert room.slots == [a, b] and a.remove.isHidden() and room.graphs.metrics.table.columnCount() == 4


def _check_trails(room):
    """Scie: spente di base, solo nei sovrapposti; si allungano o sono intere."""
    trails = room.trails
    assert trails.mode == "off"
    room.over_chip.setChecked(True)
    assert all(not p.trails for p in room.canvas.poses)
    room.clock.seek(0)
    trails.choose("grow")
    start = [len(p.trails[0][0]) for p in room.canvas.poses]
    assert len(room.canvas.poses[0].trails) == len(trails.joints) and start == [1, 1]
    room.clock.seek(room.clock.n - 1)
    end = [len(p.trails[0][0]) for p in room.canvas.poses]
    trails.choose("full")
    room.clock.seek(0)
    assert [len(p.trails[0][0]) for p in room.canvas.poses] == end and end[0] > 1
    room.canvas.grab()
    before = set(trails.joints)
    trails.show_joint("knee", False)
    assert len(room.canvas.poses[0].trails) == len(before - {"knee"})
    trails.show_joint("knee", "knee" in before)
    trails.choose("off")
    room.side_chip.setChecked(True)
    trails.choose("full")
    assert all(len(s.view._trails[0]) == len(trails.joints) for s in room.slots)    # anche affiancati
    room.slots[0].view.grab()
    trails.choose("off")
    assert all(not s.view._trails[0] for s in room.slots)


def _check_bar(room):
    """Traiettoria nel confronto: spenta di base, poi nei due modi, con il colore del lato."""
    from kinemetra.barbell.annotations import Annotations, with_follow
    from kinemetra.barbell.shapes import circle
    from kinemetra.ui.duel_bar import bar_track

    a, b = room.slots
    ann = Annotations()
    for i in range(0, 46, 5):
        ann.set_frame(i, with_follow([circle(80, 90 - i, 12)], 0))
    for s in (a, b):
        assert s.track is None
        s.track = ann.trajectory(len(s.full.points), s.full.fps, [(r.start, r.end) for r in s.reps])
    assert bar_track(a.path, a.full.fps, len(a.full.points), a.reps) is None     # nessun file: niente
    room.bar.reset_style()
    room.refresh()
    assert a.view._bar is None
    room.clock.seek(10)
    room.bar.choose(path="grow")
    path, current, _diameter, marks, dot = a.view._bar
    assert current is None and dot is not None and marks == [] and 1 < len(path) < 21
    assert a.view.style.bar_color == room.bar.look().bar_color != a.color     # mai come lo scheletro
    room.bar.choose(disc=True)
    assert a.view._bar[1] is not None
    room.over_chip.setChecked(True)
    assert all(p.bar is not None for p in room.canvas.poses)
    colors = [p.style.bar_color for p in room.canvas.poses]
    assert colors == [p.color for p in room.canvas.poses]            # di base come lo scheletro
    assert {p.style.bar_stroke for p in room.canvas.poses} == {"dot"}
    room.bar.set_value("stroke", "dash")                             # stile cambiato da dentro il confronto
    room.bar.set_value("width", 6.0)
    room.bar.set_value("color_A", "#112233")
    first = room.canvas.poses[0].style
    assert (first.bar_stroke, first.bar_width, first.bar_color) == ("dash", 6.0, "#112233")
    room.bar.reset_style()
    first = room.canvas.poses[0].style
    assert (first.bar_stroke, first.bar_color) == ("dot", a.color)
    room.canvas.grab()
    room.bar.choose(path="off", disc=False)
    assert all(p.bar is None for p in room.canvas.poses)
    room.side_chip.setChecked(True)
    assert a.view._bar is None
    for s in (a, b):
        s.track = None
    room.refresh()
    room.clock.seek(0)


@needs_ffmpeg
def test_dal_video_alla_stanza_affiancati_e_sovrapposti(win, clip, monkeypatch):  # noqa: F811
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.panel.static.setChecked(False)  # la posa finta segue il riquadro
    an.analyze()
    _wait(win)
    for a, b in ((2, 20), (25, 45)):
        win.player.seek(a)
        win.set_in()
        win.player.seek(b)
        win.reps.mark()
    win.show()
    win.resize(1200, 800)
    win.player.seek(30)
    win.show_duel()
    room = win.duel
    _load_done(room)
    a, b = room.slots
    assert win.stack.currentWidget() is room and a.rep == 1 and (a.lift().start, a.lift().end) == (25, 45)
    assert [c.text() for c in a.chips] == ["Video intero", "Rep 1", "Rep 2"]
    assert b.lift() is None and room.clock.n == 21
    assert room.real_chip.isChecked() and room.mode == "real"      # di default niente normalizzazione
    room.pct_chip.setChecked(True)
    room.load(b, str(win.working))
    _load_done(room)
    assert b.rep == 0 and room.clock.n == 21
    chips = {c.text(): c for c in room.graphs.chips._chips}
    for name in ("knee", "hip"):
        chips[name].setChecked(True)
    QApplication.processEvents()
    assert set(room.graphs.plots) >= {"knee", "hip"}              # piu' angoli assieme
    assert a.view._angles == []                                   # goniometri: solo se richiesti
    room.gonio_chip.setChecked(True)
    assert len(a.view._angles) == len(room.graphs.visible_keys()) and len(b.view._angles) > 0
    room.gonio_chip.setChecked(False)
    assert "%" in room.time.text() and " s" in room.time.text()
    _check_bar(room)
    _check_difference(room)
    _check_trails(room)
    _check_many(room)
    plot = room.graphs.plots["knee"]
    plot.setXRange(10, 20)
    plot.recenter_btn.click()
    assert plot.viewRange()[0][0] <= 0 and plot.viewRange()[0][1] >= 99
    metrics = room.graphs.metrics
    head_chip = next(c for c in room.findChildren(type(room.gonio_chip)) if c.text() == "Metriche")
    head_chip.setChecked(True)
    assert metrics.isVisible() and metrics.table.rowCount() >= 9      # durata + 4 righe per i 2 angoli
    assert metrics.table.item(0, 0).text() == "Durata (s)"
    assert len(metrics.table.item(0, 1).text().split(".")[1]) == 2      # secondi
    assert len(metrics.table.item(1, 1).text().split(".")[1]) == 1      # gradi
    combo = room.graphs.quantity
    combo.setCurrentIndex(combo.findData("vel"))
    assert "°/s" in room.graphs.plots["knee"].getAxis("left").labelText
    combo.setCurrentIndex(combo.findData("angle"))
    metrics.csv.click()
    assert len(list(win.working.parent.glob("*-rep2_vs_*-rep1.compare.csv"))) == 1
    head_chip.setChecked(False)
    room.clock.seek(room.clock.n - 1)
    assert room.current_frames() == [45, 20]                      # fine con fine
    win.go_home()
    win.back_to_video()                                            # punti chiave: nel video, con F
    monkeypatch.setattr(key_names, "ask_name", lambda parent, current: "fondo")
    for frame in (8, 35):
        win.player.seek(frame)
        win.reps.toggle_key()
    assert win.timeline._keys == [8, 35] and win.timeline._key_names == ["fondo", "fondo"]
    assert '[35, "fondo"]' in win.working.with_suffix(".reps.json").read_text()
    assert not win.timeline.grab().isNull()
    win.show_duel()
    _load_done(room)
    room.keys_chip.setChecked(True)
    assert room.mode == "keys" and a.lift().keys == [35] and b.lift().keys == [8]
    room.clock.seek(round((room.clock.n - 1) * 0.5))
    assert "%" in room.time.text() and room.graphs.metrics.table.rowCount() >= 11     # anche le fasi
    assert sorted(m[1] for m in room.slider.marks) == ["fondo", "fondo"] and not room.slider.grab().isNull()
    apply_found(room, "knee", "min")
    assert room.graphs.find.isEnabled()
    room.pct_chip.setChecked(True)
    room.clock.seek(room.clock.n - 1)
    room.over_chip.setChecked(True)
    QApplication.processEvents()
    assert room.size.isVisible() and not room.size_chip.isChecked() and room.size.value == 1.0
    room.size_chip.setChecked(True)
    assert room.size.value == pytest.approx(size_ratio(a.lift(), b.lift()), abs=0.01)
    room.size.spin.setValue(1.3)                                  # a mano: l'automatica si spegne
    assert room.size.value == 1.3 and not room.size_chip.isChecked()
    head = INDEX["l_shoulder"]
    scaled = room.canvas.poses[1].xy[head].copy()
    room.size.slider.setValue(80)                                 # cursore e casella vanno insieme
    assert room.size.value == 0.8 and room.canvas.poses[1].xy[head] == pytest.approx(scaled / 1.3 * 0.8, nan_ok=True)
    wheel = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, 120), Qt.MouseButton.NoButton,
                        Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(room.size.slider, wheel)
    assert room.size.value == 0.81
    room.size.spin.setValue(1.0)
    assert room.size.slider.value() == 100
    room.size_chip.setChecked(True)
    room.size.one.click()                                          # Reset: 1,00 e automatica spenta
    assert room.size.value == 1.0 and room.size.slider.value() == 100 and not room.size_chip.isChecked()
    assert scaled == pytest.approx(room.canvas.poses[1].xy[head] * 1.3, nan_ok=True)
    assert room.canvas.isVisible() and not a.pages.isVisible() and len(room.canvas.poses) == 2
    assert not room.canvas.grab().isNull()
    room.real_chip.setChecked(True)
    assert room.clock.n == 21 and room.current_frames() == [45, 20]
    room.clock.seek(0)
    room.clock.play()
    assert room.clock.playing
    win.go_home()
    assert not room.clock.playing and win.stack.currentWidget() is win.library
    win.show_duel()                                               # ritorno: scelte e rep restano
    _load_done(room)
    assert a.rep == 1 and b.rep == 0
    room.side_chip.setChecked(True)
    QApplication.processEvents()
    bone = "l_knee|l_ankle"                                        # togli e rimetti, come nel video normale
    a.view.element_clicked.emit("bone", bone, room.mapToGlobal(room.rect().center()))
    room.skeleton.menu.actions()[0].trigger()
    assert a.view.style.hidden_bones == (bone,) == b.view.style.hidden_bones       # stesso video: vale per i due
    assert win.appearance.style().hidden_bones == (bone,)         # anche l'editor lo vede
    assert win.working.with_suffix(".look.json").is_file()
    room.skeleton_btn.click()
    actions = {x.text(): x for x in room.skeleton.menu.actions()}
    actions["Gambe"].setChecked(False)
    assert "legs" not in a.view.style.parts and not win.appearance.parts["legs"].isChecked()
    room.skeleton_btn.click()
    {x.text(): x for x in room.skeleton.menu.actions()}["Rimostra tutto"].trigger()
    assert a.view.style.hidden_bones == () and "legs" in a.view.style.parts
    assert win.appearance.parts["legs"].isChecked()
    room.over_chip.setChecked(True)                               # clic sugli scheletri sovrapposti
    QApplication.processEvents()
    room.clock.seek(0)
    pose = room.canvas.poses[0]
    mid = (pose.xy[INDEX["l_knee"]] + pose.xy[INDEX["l_ankle"]]) / 2
    QTest.mouseClick(room.canvas, Qt.MouseButton.LeftButton, pos=room.canvas.map(*mid).toPoint())
    assert [x.text().split("Nascondi ")[0] for x in room.skeleton.menu.actions()][0] in ("", "A · ")
    room.skeleton.menu.close()
    a.change.click()
    assert a.lift() is None
    win.duel.close_videos()
