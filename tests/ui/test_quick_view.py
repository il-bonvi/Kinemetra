import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("cv2")
pytest.importorskip("pyqtgraph")

from conftest import needs_ffmpeg
from test_analysis import _open, _wait, win  # noqa: F401  (win è una fixture)

from kinemetra.ui.appearance_link import look_path


@needs_ffmpeg
def test_gli_interruttori_sul_video_non_toccano_aspetto(win, clip):  # noqa: F811
    _open(win, clip)
    chips = win.quick.chips
    assert not chips["skeleton"].isEnabled() and not chips["path"].isEnabled()
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.panel.static.setChecked(False)  # la posa finta segue il riquadro
    an.analyze()
    _wait(win)
    win.player.seek(10)
    assert chips["skeleton"].isChecked() and not chips["trail"].isChecked()
    saved = win.appearance.style()
    on_disk = look_path(win.working).read_text(encoding="utf-8") if look_path(win.working).is_file() else None

    chips["skeleton"].click()
    assert win.view._skeleton is None and win.analysis_panel.skeleton.isChecked()
    chips["trail"].click()
    assert win.view._trails[0]                       # accesa al volo anche se in Aspetto è spenta
    win.player.seek(15)
    assert win.view._skeleton is None and win.view._trails[0]
    assert win.appearance.style() == saved
    now = look_path(win.working).read_text(encoding="utf-8") if look_path(win.working).is_file() else None
    assert now == on_disk

    win.analysis_panel.skeleton.toggle()             # tasto S: si torna a seguire Aspetto
    win.analysis_panel.skeleton.toggle()
    assert chips["skeleton"].isChecked() and win.view._skeleton is not None
    win.appearance.trails.toggle()                   # tasto W
    win.appearance.trails.toggle()
    assert not chips["trail"].isChecked() and not win.view._trails[0]

    chips["trail"].click()
    _open(win, clip)                                 # riaprendo si riparte da Aspetto
    assert not chips["trail"].isChecked()


@needs_ffmpeg
def test_inversioni_dell_anca_su_video_e_grafico(win, clip):  # noqa: F811
    _open(win, clip)
    an = win.analysis
    an.start_pick()
    _wait(win)
    an._on_click(80, 60)
    an.panel.static.setChecked(False)  # la posa finta segue il riquadro
    an.analyze()
    _wait(win)
    assert not win.view._turns and not win.graph._turns
    win.player.seek(0)
    win.quick.chips["turns"].click()
    frame = win.graph._turns[0]
    assert not win.view._turns                        # sul video compaiono solo quando avvengono
    win.player.seek(frame - 1)
    assert not win.view._turns
    win.player.seek(frame)
    assert [t[3] for t in win.view._turns] == [frame]
    win.player.seek(win.player.n_frames - 1)
    assert [t[3] for t in win.view._turns] == win.graph._turns
    win.view.turn_clicked.emit(frame)
    assert win.player.index == frame
    win.quick.chips["turns"].click()
    assert not win.view._turns and not win.graph._turns

    hips = {"#ffa23c"}
    win.player.seek(win.player.n_frames - 1)
    win.quick.joint_actions["knee"].trigger()          # scegliere un'articolazione accende le inversioni
    assert win.quick.chips["turns"].isChecked() and win.analysis.turns.joints == {"hip", "knee"}
    assert {t[4] for t in win.view._turns} >= hips
    win.quick.joint_actions["hip"].trigger()
    assert not hips & {t[4] for t in win.view._turns}
