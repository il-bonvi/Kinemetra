import time
from datetime import date

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication, QMainWindow

from kinemetra.catalog import UNCATEGORIZED, Catalog
from kinemetra.ui import catalog_flow
from kinemetra.ui.import_bar import ImportBar
from kinemetra.ui.kit import Picker
from kinemetra.ui.library_filters import athlete_counts, filter_entries
from kinemetra.ui.library_view import LibraryView

app = QApplication.instance() or QApplication([])


def wait_until(cond, secs=5.0):
    end = time.time() + secs
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture(autouse=True)
def _clean_settings():
    cfg = QSettings("Kinemetra", "Kinemetra")
    for k in ("import_athlete", "import_lift", "import_move", "catalog_root"):
        cfg.remove(k)
    yield
    for k in ("import_athlete", "import_lift", "import_move", "catalog_root"):
        cfg.remove(k)


def _video(tmp_path, name):
    p = tmp_path / "in" / name
    p.parent.mkdir(exist_ok=True)
    p.write_bytes(b"v")
    return str(p)


def _cat(tmp_path):
    cat = Catalog(tmp_path / "radice")
    v = _video(tmp_path, "a.mp4")
    cat.add(v, "Mario", date(2026, 12, 18), "squat", 100)
    cat.add(v, "Mario", date(2026, 11, 1), "stacco")
    cat.add(v, "Anna", date(2026, 12, 5), "squat", 60)
    cat.add(v, None, None, None)
    return cat


def test_filters_and_counts(tmp_path):
    es = _cat(tmp_path).entries()
    assert len(filter_entries(es, athlete="mario")) == 2
    assert len(filter_entries(es, athlete=UNCATEGORIZED)) == 1
    assert len(filter_entries(es, lift="squat")) == 2
    assert len(filter_entries(es, text="anna 60")) == 1
    assert len(filter_entries(es, period="30d", today=date(2026, 12, 19))) == 2
    assert len(filter_entries(es, period="year", today=date(2026, 12, 19))) == 3
    assert athlete_counts(es) == {"Mario": 2, "Anna": 1, UNCATEGORIZED: 1}


def test_picker_create_vs_choose_and_uncategorized():
    p = Picker("Atleta", ["Anna", "Mario Rossi"])
    assert p.value() == UNCATEGORIZED and not p.is_new() and p.chip.isChecked()
    p.edit.setText("mario rossi")
    assert not p.is_new() and p.value() == "mario rossi"
    p.edit.setText("Luca")
    assert p.is_new() and not p.tag.isHidden() and not p.chip.isChecked()
    assert p.model.item(0).text() == "+ Crea «Luca»"                  # la prima voce è «Crea»
    p.edit.setText("ann")
    assert [p.model.item(i).text() for i in range(p.model.rowCount())] == ["+ Crea «ann»"] or \
        [p.model.item(i).text() for i in range(p.model.rowCount())][-1] == "Anna"
    p.chip.click()
    assert p.value() == UNCATEGORIZED and p.edit.text() == "" and p.tag.isHidden()
    p.edit.setText("Senza categoria")
    assert p.value() == UNCATEGORIZED                                  # vecchia dicitura = nuova


def test_library_groups_filters_and_selects(tmp_path):
    v = LibraryView()
    v.set_catalog(_cat(tmp_path))
    assert len(v.grid.cards) == 4 and v.grid.cards[0].entry.athlete == UNCATEGORIZED and v.athletes.item(0).text().startswith("Tutti")
    assert v.athletes.item(1).text().startswith(UNCATEGORIZED)          # sempre subito dopo «Tutti»
    v.athletes.setCurrentRow(2)                                         # Anna
    assert [c.entry.athlete for c in v.grid.cards] == ["Anna"]
    v.athletes.setCurrentRow(0)
    v.search.setText("stacco")
    assert len(v.grid.cards) == 1
    v.search.clear()
    c0, c2 = v.grid.cards[0], v.grid.cards[2]
    v.grid._click(c0, Qt.KeyboardModifier.NoModifier)
    v.grid._click(c2, Qt.KeyboardModifier.ShiftModifier)
    assert len(v.grid.selected()) == 3
    v.grid._click(c0, Qt.KeyboardModifier.ControlModifier)
    assert len(v.grid.selected()) == 2


def test_library_empty_and_no_root_states(tmp_path):
    v = LibraryView()
    v.set_catalog(None)
    assert v.stack.currentWidget() is v.no_root
    v.set_catalog(Catalog(tmp_path / "vuota"))
    (tmp_path / "vuota").mkdir()
    v.refresh()
    assert v.stack.currentWidget() is v.empty


def test_import_five_videos_new_athlete_without_modal_dialog(tmp_path):
    cat = Catalog(tmp_path / "radice")
    bar = ImportBar()
    paths = [_video(tmp_path, f"v{i}.mp4") for i in range(5)]
    got = []
    bar.imported.connect(got.extend)
    bar.begin(cat, paths)
    assert len(bar.rows) == 5 and not bar.header.isHidden()
    bar.all_athlete.edit.setText("Giulia Neri")                         # «Applica a tutti»
    bar.all_lift.edit.setText("squat")
    assert all(r.athlete.value() == "Giulia Neri" and r.lift.is_new() for r in bar.rows)
    bar.rows[4].lift.edit.setText("stacco")                             # un'eccezione
    bar.go_btn.click()
    assert wait_until(lambda: len(got) == 5)
    assert not bar.isVisible() and {e.athlete for e in got} == {"Giulia Neri"}
    assert sorted(e.lift for e in got) == ["squat"] * 4 + ["stacco"]
    assert all(e.video_path.is_file() for e in got) and (tmp_path / "in" / "v0.mp4").exists()    # copiati
    assert QSettings("Kinemetra", "Kinemetra").value("import_athlete") == "Giulia Neri"


def test_import_defaults_to_uncategorized_and_move(tmp_path):
    cat = Catalog(tmp_path / "radice")
    bar = ImportBar()
    src = _video(tmp_path, "x.mp4")
    opened = []
    bar.begin(cat, [src], then=opened.append)
    assert bar.header.isHidden() and bar.rows[0].athlete.value() == UNCATEGORIZED
    bar.move_act.trigger()
    bar.go_btn.click()
    assert wait_until(lambda: len(opened) == 1)
    e = cat.entries()[0]
    assert e.folder == tmp_path / "radice" / UNCATEGORIZED / e.day_text / UNCATEGORIZED
    assert opened == [str(e.video_path)] and not (tmp_path / "in" / "x.mp4").exists()    # spostato; poi si apre


def test_import_error_stays_on_row(tmp_path):
    cat = Catalog(tmp_path / "radice")
    bar = ImportBar()
    bar.begin(cat, [_video(tmp_path, "a.mp4"), str(tmp_path / "nulla.mp4")])
    bar.go_btn.click()
    assert wait_until(lambda: bar._worker is None)
    assert len(bar.rows) == 1 and "non trovato" in bar.rows[0].error.text().lower()
    assert len(cat.entries()) == 1


def test_edit_moves_several_lifts_at_once(tmp_path):
    cat = _cat(tmp_path)
    bar = ImportBar()
    es = cat.entries(athlete="Mario")
    bar.begin_edit(cat, es)
    bar.all_athlete.edit.setText("Marco")
    bar.go_btn.click()
    assert not bar.isVisible() and {e.athlete for e in cat.entries(lift=None) if e.lift != UNCATEGORIZED} == {"Anna", "Marco"}


def test_request_passes_inside_and_imports_outside(tmp_path):
    cat = _cat(tmp_path)
    QSettings("Kinemetra", "Kinemetra").setValue("catalog_root", str(cat.root))
    win = QMainWindow()
    win.library, win.import_bar = LibraryView(), ImportBar()
    got = []
    inside = str(cat.entries()[0].video_path)
    catalog_flow.request(win, inside, got.append)
    assert got == [inside] and not win.import_bar.isVisible()
    outside = _video(tmp_path, "fuori.mp4")
    catalog_flow.request(win, outside, got.append)
    assert len(got) == 1 and win.import_bar.rows                          # nessun dialogo: c'è la barra
    win.import_bar.go_btn.click()
    assert wait_until(lambda: len(got) == 2)
    assert cat.entry_of(got[1]) is not None


def test_library_menu_reorder_and_legacy_banner(tmp_path):
    cat = _cat(tmp_path)
    e = cat.entries(athlete="Anna")[0]
    moved = cat.root / "Anna" / "vecchi" / e.folder.relative_to(cat.root / "Anna")
    moved.parent.mkdir(parents=True)
    e.folder.rename(moved)
    v = LibraryView()
    v.set_catalog(cat)
    anna = [c for c in v.grid.cards if c.entry.athlete == "Anna"][0]
    assert anna.misplaced and v.legacy.isHidden()
    v.actions.reorder([anna.entry], "move")
    assert not cat.is_misplaced(cat.entries(athlete="Anna")[0])


def test_window_opens_outside_video_through_bar_then_editor(tmp_path, clip):
    from kinemetra.ui.main_window import MainWindow
    cat = Catalog(tmp_path / "radice")
    cat.root.mkdir()
    QSettings("Kinemetra", "Kinemetra").setValue("catalog_root", str(cat.root))
    win = MainWindow()
    catalog_flow.install(win)
    win.show_library()
    assert win.stack.currentWidget() is win.library
    win.open_path(str(clip))
    assert win.import_bar.rows and win.stack.currentWidget() is win.library      # prima la barra, niente apertura
    win.import_bar.go_btn.click()
    assert wait_until(lambda: win.player.loaded, 30)
    assert win.stack.currentWidget() is win.editor_room and len(cat.entries()) == 1
    win.toggle_library()
    assert win.stack.currentWidget() is win.library and len(win.library.grid.cards) == 1
    win.player.close()


def test_home_button_and_tool_rail_structure(tmp_path):
    from kinemetra.ui.main_window import MainWindow
    win = MainWindow()
    assert win.menuBar().actions()[0] is win.home_action                # Home è la prima voce della barra
    assert win.stack.currentWidget() is win.editor_room and win.current_panel() is None    # pannello chiuso di base
    win.home_action.trigger()
    assert win.stack.currentWidget() is win.library
    win.home_action.trigger()                                           # già in Libreria: non succede nulla
    assert win.stack.currentWidget() is win.library
    win.toggle_library()                                                # Ctrl+L torna all'editor
    assert win.stack.currentWidget() is win.editor_room
    for i, panel in enumerate((win.panel, win.analysis_panel, win.correct_panel, win.bar_panel, win.appearance)):
        win.toggle_tool(i)
        assert win.current_panel() is panel and win.editor.rail.buttons[i].isChecked()
    win.toggle_tool(4)                                                  # stesso strumento: chiude
    assert win.current_panel() is None and not any(b.isChecked() for b in win.editor.rail.buttons)
    win.show_panel(win.panel)
    win.cancel_pick()                                                   # Esc senza scelte in corso: chiude il pannello
    assert win.current_panel() is None
    win.editor.rail.buttons[1].click()                                  # dalla rail
    assert win.current_panel() is win.analysis_panel
    win.editor.rail.buttons[1].click()
    assert win.current_panel() is None


def test_drag_cards_onto_athlete(tmp_path):
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QDropEvent

    from kinemetra.ui.library_drag import pack

    cat = _cat(tmp_path)
    lib = LibraryView()
    lib.resize(900, 600)
    lib.show()
    lib.set_catalog(cat)
    mario = [e for e in cat.entries() if e.athlete == "Mario"]
    anna_row = next(r for r in range(lib.athletes.count()) if lib.athletes.item(r).data(Qt.ItemDataRole.UserRole) == "Anna")
    pos = lib.athletes.visualItemRect(lib.athletes.item(anna_row)).center()
    mime = pack([e.folder for e in mario])          # il QDropEvent non possiede i dati: restano vivi qui
    ev = QDropEvent(QPointF(pos), Qt.DropAction.MoveAction, mime,
                    Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    lib.athletes.dropEvent(ev)
    assert {e.athlete for e in cat.entries() if e.lift in ("squat", "stacco")} == {"Anna"}
    assert len(cat.entries(athlete="Anna")) == 3
    # «Tutti» (riga 0) non è una destinazione
    tutti = lib.athletes.visualItemRect(lib.athletes.item(0)).center()
    assert lib.athletes._target(tutti) is None


def test_refresh_without_changes_keeps_cards(tmp_path):
    cat = _cat(tmp_path)
    lib = LibraryView()
    lib.resize(900, 600)
    lib.show()
    lib.set_catalog(cat)
    before = [id(c) for c in lib.grid.cards]
    lib.refresh()                       # p.es. la finestra torna attiva: le schede non vengono ricreate
    assert [id(c) for c in lib.grid.cards] == before


def test_catalog_settings_dialog(tmp_path):
    from kinemetra.ui.catalog_settings import CatalogSettings

    cat = _cat(tmp_path)
    dlg = CatalogSettings(cat, lambda: None)
    assert str(cat.root) in dlg.root.text()
    assert dlg.types.names.count() == len(cat.lifts())
    assert dlg.legacy_btn.isHidden()
    dlg.types._try(cat.add_lift_type, "girata")
    assert "girata" in cat.lifts() and dlg.types.names.count() == len(cat.lifts())


def test_settings_button_and_library_shortcut_stay_in_library(tmp_path):
    lib = LibraryView()
    got = []
    lib.settings_requested.connect(lambda: got.append(1))
    lib.settings_btn.click()
    assert got == [1]



def test_import_uses_athlete_selected_in_library(tmp_path):
    cat = _cat(tmp_path)
    QSettings("Kinemetra", "Kinemetra").setValue("import_athlete", "Anna")
    bar = ImportBar()
    for chosen, shown in (("Mario", "Mario"), (None, "Anna"), (UNCATEGORIZED, UNCATEGORIZED)):
        bar.begin(cat, [_video(tmp_path, "a.mp4")], athlete=chosen)
        assert bar.rows[0].athlete.value() == shown
