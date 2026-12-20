from datetime import date

import pytest

from kinemetra.catalog import Catalog, clean_name


def _video(tmp_path, name="clip.mp4"):
    p = tmp_path / "in" / name
    p.parent.mkdir(exist_ok=True)
    p.write_bytes(b"video")
    return p


def test_clean_name():
    assert clean_name('  Mario: "Rossi"/  ') == "Mario Rossi"
    with pytest.raises(ValueError):
        clean_name(" ./ ")


def test_add_creates_folder_layout_and_copies(tmp_path):
    cat = Catalog(tmp_path / "radice")
    src = _video(tmp_path)
    e = cat.add(src, "Mario", date(2026, 12, 18), "squat", 100.0)
    assert e.folder == tmp_path / "radice" / "Mario" / "2026-12-18" / "squat_100kg"
    assert e.video_path.read_bytes() == b"video" and src.exists()
    e2 = cat.add(src, "mario", date(2026, 12, 18), "squat", 100.0)      # stesso atleta, stessa alzata
    assert e2.athlete == "Mario" and e2.folder.name == "squat_100kg_2"
    e3 = cat.add(src, "Mario", date(2026, 12, 18), "stacco")
    assert e3.folder.name == "stacco" and e3.load_kg is None
    assert cat.add(_video(tmp_path, "b.mp4"), "Anna", date(2026, 12, 1), "squat", 102.5, move=True).folder.name == "squat_102.5kg"
    assert not (tmp_path / "in" / "b.mp4").exists()


def test_entries_sorted_filtered_and_lists(tmp_path):
    cat = Catalog(tmp_path / "r")
    src = _video(tmp_path)
    cat.add(src, "Mario", date(2026, 12, 1), "squat", 90)
    cat.add(src, "Mario", date(2026, 12, 18), "stacco", 140)
    cat.add(src, "Anna", date(2026, 11, 5), "squat")
    assert [(e.athlete, e.day.day) for e in cat.entries()] == [("Anna", 5), ("Mario", 18), ("Mario", 1)]
    assert [e.lift for e in cat.entries(athlete="mario", lift="SQUAT")] == ["squat"]
    assert len(cat.entries(since=date(2026, 12, 1), until=date(2026, 12, 10))) == 1
    assert cat.athletes() == ["Anna", "Mario"] and {"squat", "stacco"} <= set(cat.lifts())
    assert cat.entries()[0].label() == "2026-11-05 · squat"
    assert cat.entries()[1].label() == "2026-12-18 · stacco · 140 kg"


def test_update_moves_folder_with_its_files_and_prunes(tmp_path):
    cat = Catalog(tmp_path)
    e = cat.add(_video(tmp_path), "Mario", date(2026, 12, 18), "squat", 100)
    (e.folder / "clip.kinemetra.mp4.npz").write_bytes(b"cache")        # file dell'analisi: seguono la cartella
    moved = cat.update(e, athlete="Anna", load_kg=105)
    assert moved.folder == tmp_path / "Anna" / "2026-12-18" / "squat_105kg"
    assert (moved.folder / "clip.kinemetra.mp4.npz").exists() and not (tmp_path / "Mario" / "2026-12-18").exists()
    assert cat.entries()[0].load_kg == 105
    assert cat.update(moved, load_kg=None).load_kg is None
    a = cat.add(_video(tmp_path), "Anna", date(2026, 12, 18), "stacco")
    b = cat.add(_video(tmp_path), "Anna", date(2026, 12, 1), "stacco")
    assert cat.update(b, day=date(2026, 12, 18)).folder.name == "stacco_2"     # niente sovrascritture
    assert a.folder.exists()


def test_bad_entry_is_reported_not_fatal(tmp_path):
    cat = Catalog(tmp_path)
    cat.add(_video(tmp_path), "Mario", date(2026, 12, 18), "squat")
    bad = tmp_path / "Mario" / "2026-12-19" / "rotta"
    bad.mkdir(parents=True)
    (bad / "lift.json").write_text("{non json", encoding="utf-8")
    assert len(cat.entries()) == 1 and len(cat.problems) == 1
    with pytest.raises(FileNotFoundError):
        cat.add(tmp_path / "nulla.mp4", "Mario", date(2026, 12, 18), "squat")
    with pytest.raises(ValueError):
        cat.add(_video(tmp_path), "Mario", date(2026, 12, 18), "squat", -5)


def test_uncategorized_and_no_date(tmp_path):
    from kinemetra.catalog import NO_DATE, UNCATEGORIZED
    cat = Catalog(tmp_path / "r")
    e = cat.add(_video(tmp_path), None, None, None)
    assert (e.athlete, e.lift, e.day) == (UNCATEGORIZED, UNCATEGORIZED, None)
    assert e.folder == tmp_path / "r" / UNCATEGORIZED / NO_DATE / UNCATEGORIZED
    assert cat.entries()[0].day is None and cat.entries()[0].label() == f"{NO_DATE} · {UNCATEGORIZED}"
    assert cat.entries(since=date(2020, 1, 1)) == []              # senza data: fuori dai filtri per data
    moved = cat.update(e, athlete="Mario", day=date(2026, 12, 18), lift="squat")
    assert moved.folder == tmp_path / "r" / "Mario" / "2026-12-18" / "squat"
    assert cat.update(moved, day=None).day is None
    assert cat.entry_of(moved.video_path) is None                   # la vecchia posizione non è più valida
    assert cat.entry_of(cat.entries()[0].video_path).athlete == "Mario"
    assert cat.entry_of(tmp_path / "in" / "clip.mp4") is None       # fuori dal catalogo


def test_create_athletes_and_lift_types_without_importing(tmp_path):
    cat = Catalog(tmp_path / "r")
    assert cat.lifts() == [] and cat.athletes() == []                                 # nessun tipo predefinito
    assert cat.add_athlete("Mario Rossi") == "Mario Rossi" and cat.add_athlete("mario rossi") == "Mario Rossi"
    assert cat.athletes() == ["Mario Rossi"] and cat.entries() == []
    assert cat.add_lift_type("Clean: jerk") == "Clean jerk" and "Clean jerk" in cat.lifts()
    assert cat.add_lift_type("squat") == "squat" and cat.add_lift_type("SQUAT") == "squat"
    cat.remove_lift_type("Clean jerk")
    assert "Clean jerk" not in cat.lifts()
    cat.remove_athlete("Mario Rossi")
    assert cat.athletes() == []


def test_rename_and_merge_athlete_and_rename_lift_type(tmp_path):
    cat = Catalog(tmp_path / "r")
    v = _video(tmp_path)
    e = cat.add(v, "Mario", date(2026, 12, 18), "squat", 100)
    cat.add(v, "Mario Rossi", date(2026, 12, 18), "squat", 100)
    assert cat.rename_athlete("Mario", "Marco") == "Marco"
    assert [x.athlete for x in cat.entries()] == ["Marco", "Mario Rossi"] and not (tmp_path / "r" / "Mario").exists()
    assert cat.rename_athlete("Marco", "mario rossi") == "Mario Rossi"            # unione
    assert {x.folder.name for x in cat.entries()} == {"squat_100kg", "squat_100kg_2"} and not (tmp_path / "r" / "Marco").exists()
    assert cat.rename_lift_type("squat", "accosciata") == "accosciata"
    assert {x.lift for x in cat.entries()} == {"accosciata"} and "squat" not in cat.lifts()
    with pytest.raises(ValueError):
        cat.remove_lift_type("accosciata")
    with pytest.raises(ValueError):
        cat.remove_athlete("Mario Rossi")
    assert e.video  # (la voce originale resta un oggetto valido)


def _make(cat, tmp_path, athlete="Mario", day=date(2026, 12, 18), lift="squat", load=None):
    return cat.add(_video(tmp_path), athlete, day, lift, load)


def test_scan_finds_lifts_at_any_depth_and_flags_misplaced(tmp_path):
    cat = Catalog(tmp_path / "r")
    e = _make(cat, tmp_path, load=100)
    assert not cat.is_misplaced(e)
    moved = tmp_path / "r" / "Mario" / "vecchi" / "2026-12-18" / "squat_100kg"        # spostata a mano di un livello
    moved.parent.mkdir(parents=True)
    e.folder.rename(moved)
    found = cat.entries()
    assert len(found) == 1 and found[0].folder == moved and cat.is_misplaced(found[0])
    assert cat.entry_of(moved / "clip.mp4").athlete == "Mario"
    fixed = cat.reorder(found[0])
    assert fixed.folder == tmp_path / "r" / "Mario" / "2026-12-18" / "squat_100kg" and not cat.is_misplaced(fixed)
    assert not (tmp_path / "r" / "Mario" / "vecchi" / "2026-12-18" / "squat_100kg").exists()


def test_adopt_path_updates_lift_json_from_folder(tmp_path):
    cat = Catalog(tmp_path / "r")
    e = _make(cat, tmp_path, load=100)
    renamed = tmp_path / "r" / "Anna" / "2026-11-02" / "stacco_140kg_2"
    renamed.parent.mkdir(parents=True)
    e.folder.rename(renamed)
    got = cat.adopt_path(cat.entries()[0])
    assert (got.athlete, got.day, got.lift, got.load_kg) == ("Anna", date(2026, 11, 2), "stacco", 140.0)
    assert not cat.is_misplaced(cat.entries()[0])
    deep = tmp_path / "r" / "Anna" / "x" / "y" / "z"
    deep.parent.mkdir(parents=True)
    renamed.rename(deep)
    with pytest.raises(ValueError):
        cat.adopt_path(cat.entries()[0])


def test_uncategorized_is_special_and_legacy_name_merges(tmp_path):
    from kinemetra.catalog import LEGACY_UNCATEGORIZED, UNCATEGORIZED
    cat = Catalog(tmp_path / "r")
    new = cat.add(_video(tmp_path), "Senza categoria", None, "Senza categoria")      # vecchia dicitura = nuova
    assert (new.athlete, new.lift) == (UNCATEGORIZED, UNCATEGORIZED)
    with pytest.raises(ValueError):
        cat.rename_athlete(UNCATEGORIZED, "Altro")
    with pytest.raises(ValueError):
        cat.remove_athlete(UNCATEGORIZED)
    old = tmp_path / "r" / LEGACY_UNCATEGORIZED / "Senza data" / LEGACY_UNCATEGORIZED       # catalogo vecchio
    old.mkdir(parents=True)
    from kinemetra.catalog.entry import LiftEntry, write_entry
    write_entry(LiftEntry(LEGACY_UNCATEGORIZED, None, LEGACY_UNCATEGORIZED, None, "clip.mp4", old))
    (old / "clip.mp4").write_bytes(b"v")
    assert cat.legacy_found() and len(cat.entries()) == 2                        # nessuno spostamento da solo
    assert cat.merge_legacy() == 1 and not cat.legacy_found()
    assert {e.athlete for e in cat.entries()} == {UNCATEGORIZED} and not (tmp_path / "r" / LEGACY_UNCATEGORIZED).exists()


def test_remove_deletes_folder_and_only_inside_root(tmp_path):
    cat = Catalog(tmp_path / "r")
    e = _make(cat, tmp_path)
    cat.remove(e)
    assert not e.folder.exists() and not e.folder.parent.exists() and cat.entries() == []
    outside = e.with_changes(folder=tmp_path / "in")
    with pytest.raises(ValueError):
        cat.remove(outside)
    assert (tmp_path / "in" / "clip.mp4").exists()
