from datetime import date

from PySide6.QtWidgets import QApplication

from kinemetra.catalog import UNCATEGORIZED, Catalog
from kinemetra.ui.catalog_dialog import LiftDialog
from kinemetra.ui.catalog_window import CatalogWindow

app = QApplication.instance() or QApplication([])


def _cat(tmp_path):
    cat = Catalog(tmp_path / "radice")
    v = tmp_path / "a.mp4"
    v.write_bytes(b"v")
    cat.add(v, "Mario", date(2026, 12, 18), "squat", 100)
    cat.add(v, "Mario", date(2026, 12, 1), "stacco")
    cat.add(v, "Anna", date(2026, 12, 5), "squat", 60)
    return cat


def test_window_groups_filters_and_opens(tmp_path):
    opened = []
    w = CatalogWindow(_cat(tmp_path), opened.append)
    assert w.tree.topLevelItemCount() == 2 and "3 alzate" in w.info.text()
    w.lift.setCurrentText("squat")
    assert "2 alzate" in w.info.text()
    w.athlete.setCurrentText("Mario")
    assert "1 alzate" in w.info.text()
    leaf = w.tree.topLevelItem(0).child(0).child(0)
    leaf.setSelected(True)
    assert w.open_btn.isEnabled()
    w.open_selected()
    assert opened and opened[0].endswith("a.mp4") and "squat_100kg" in opened[0]


def test_dialog_defaults_to_uncategorized(tmp_path):
    cat = _cat(tmp_path)
    video = tmp_path / "a.mp4"
    d = LiftDialog(cat, video=str(video))
    assert d.values()["athlete"] == UNCATEGORIZED and d.values()["lift"] == UNCATEGORIZED
    assert d.values()["day"] is not None and d.values()["load_kg"] is None       # data = quella del file
    d._accept()
    assert d.result() == 1                                                      # si può accettare senza compilare
    d.athlete.setCurrentText("Luca")
    d.no_day.setChecked(True)
    d.load.setValue(82.5)
    v = d.values()
    assert v["athlete"] == "Luca" and v["day"] is None and v["load_kg"] == 82.5
    d.athlete.setCurrentText("  ")
    assert d.values()["athlete"] == UNCATEGORIZED
    missing = LiftDialog(cat, video=str(tmp_path / "nulla.mp4"))
    missing._accept()
    assert missing.result() == 0 and "esiste" in missing.error.text()


def test_window_lists_empty_athletes_and_manages_names(tmp_path):
    cat = _cat(tmp_path)
    cat.add_athlete("Luca")
    w = CatalogWindow(cat, lambda p: None)
    names = [w.tree.topLevelItem(i).text(0) for i in range(w.tree.topLevelItemCount())]
    assert names == ["Anna", "Luca  (nessuna alzata)", "Mario"]
    w.tree.topLevelItem(1).setSelected(True)
    assert w.rename_btn.isEnabled() and not w.edit_btn.isEnabled()
    w.remove_athlete()                                            # vuoto: si elimina
    assert "Luca" not in cat.athletes()
    w.tree.topLevelItem(0).setSelected(True)                      # Anna ha alzate: resta (il messaggio è mockato)
    import kinemetra.ui.catalog_window as cw
    cw.QMessageBox.warning = lambda *a, **k: None
    w.remove_athlete()
    assert "Anna" in cat.athletes()


def test_gate_catalogs_outside_video_and_lets_inside_pass(tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QMainWindow

    from kinemetra.ui import catalog_flow
    (tmp_path / "radice").mkdir()
    QSettings("Kinemetra", "Kinemetra").setValue("catalog_root", str(tmp_path / "radice"))
    cat = Catalog(tmp_path / "radice")
    outside = tmp_path / "fuori.mp4"
    outside.write_bytes(b"v")
    win = QMainWindow()

    def fake_import(c, parent, video=""):
        return c.add(video)                                       # tutto «Senza categoria»

    monkeypatch.setattr(catalog_flow, "import_dialog", fake_import)
    got = catalog_flow.ensure(win, str(outside))
    assert got != str(outside) and cat.entry_of(got) is not None
    assert catalog_flow.ensure(win, got) == got                   # già dentro: passa subito
    monkeypatch.setattr(catalog_flow, "import_dialog", lambda *a, **k: None)
    assert catalog_flow.ensure(win, str(outside)) is None         # annullato: il video non si apre
    QSettings("Kinemetra", "Kinemetra").remove("catalog_root")
