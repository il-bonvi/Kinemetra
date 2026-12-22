import json
import os
from datetime import date

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication

from kinemetra.ui.appearance_link import look_path
from kinemetra.ui.duel_look import LookStore
from kinemetra.ui.duel_look_menu import skeleton_menu
from kinemetra.ui.duel_picker import Choice, group_choices
from kinemetra.ui.overlay_style import OverlayStyle


def test_segmenti_salvati_nel_look_del_video_senza_toccare_il_resto(tmp_path):
    video = tmp_path / "x.kinemetra.mp4"
    look_path(video).write_text(json.dumps({**OverlayStyle(bone_width=5.0).to_dict(), "hidden_curves": ["knee"]}))
    store = LookStore(OverlayStyle)
    store.set_part(video, "arms", False)
    store.hide(video, "bone", "l_knee|l_ankle")
    store.hide(video, "point", "nose")
    data = json.loads(look_path(video).read_text())
    assert "arms" not in data["parts"] and data["hidden_bones"] == ["l_knee|l_ankle"]
    assert data["hidden_points"] == ["nose"] and data["bone_width"] == 5.0 and data["hidden_curves"] == ["knee"]
    store.forget()
    assert store.style(video).bone_hidden("l_knee", "l_ankle")          # riletto dal file
    store.show(video, "bone", "l_knee|l_ankle")
    assert store.style(video).hidden_bones == ()
    store.show_all(video)
    st = store.style(video)
    assert st.parts == OverlayStyle().parts and st.hidden_points == ()


def test_video_mai_ritoccato_usa_l_aspetto_attuale(tmp_path):
    video = tmp_path / "y.kinemetra.mp4"
    store = LookStore(lambda: OverlayStyle(hidden_points=("nose",)))
    assert store.style(video).point_hidden("nose") and not look_path(video).exists()
    store.set_part(video, "feet", False)
    assert look_path(video).is_file()


def test_raggruppamento_per_atleta_alzata_e_data():
    def c(name, lift, day):
        return Choice(f"{name}{lift}{day}", "", True, athlete=name, lift=lift, day=day)

    videos = [c("Marco", "squat", date(2026, 12, 1)), c("Marco", "Squat", date(2026, 12, 15)),
              c("Luca", "stacco", None)]
    by_athlete = group_choices(videos, "athlete")
    assert [(t, [s for s, _ in subs]) for t, subs in by_athlete] == [("Luca", ["stacco"]), ("Marco", ["Squat"])]
    assert [v.day.day for v in by_athlete[1][1][0][1]] == [15, 1]       # recenti prima
    assert [t for t, _ in group_choices(videos, "lift")] == ["Squat", "stacco"]
    assert [t for t, _ in group_choices(videos, "date")] == ["15/12/2026", "01/12/2026", "Senza data"]


def test_un_solo_menu_vale_per_a_e_b(tmp_path):
    app = QApplication.instance() or QApplication([])
    a, b = tmp_path / "a.kinemetra.mp4", tmp_path / "b.kinemetra.mp4"
    store = LookStore(OverlayStyle)
    store.set_part(a, "arms", False)
    store.hide(b, "point", "nose")
    menu = skeleton_menu(store, [("A", a), ("B", b)], lambda fn: fn())
    actions = {x.text(): x for x in menu.actions()}
    assert not actions["Braccia  (solo in B)"].isChecked()
    actions["Braccia  (solo in B)"].setChecked(True)
    actions["Gambe"].setChecked(False)
    assert all("arms" in store.style(v).parts and "legs" not in store.style(v).parts for v in (a, b))
    assert any(t.startswith("B · Rimostra punto") for t in actions)
    actions["Rimostra tutto"].trigger()
    assert all(store.style(v).parts == OverlayStyle().parts for v in (a, b))
    assert store.style(b).hidden_points == () and app is not None
