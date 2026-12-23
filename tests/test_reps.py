import pytest

from kinemetra.reps import RepList, load_reps, reps_path, save_reps


def test_punti_chiave_salvati_con_le_rep(tmp_path):
    video = tmp_path / "x.kinemetra.mp4"
    r = RepList()
    r.add(10, 50)
    assert r.toggle_key(30) and r.toggle_key(20) and not r.toggle_key(20)
    r.toggle_key(40)
    assert r.move_key(0, 45, 100) == 39 and r.keys_in(10, 50) == [39, 40]
    r.set_keys_in(10, 50, [25])
    save_reps(video, r)
    assert load_reps(video, 100).keys == [25] and load_reps(video, 20).keys == []


def test_add_ordine_confine_e_sovrapposizione():
    r = RepList()
    r.add(50, 90)
    assert r.add(10, 50) == 0                     # confine condiviso ammesso, ordine di tempo
    for bad in ((40, 60), (10, 50), (0, 100), (60, 60), (-1, 5)):
        with pytest.raises(ValueError):
            r.add(*bad)
    assert [(x.start, x.end) for x in r] == [(10, 50), (50, 90)]


def test_at_e_vicine():
    r = RepList()
    r.add(10, 20)
    r.add(20, 30)
    r.add(40, 50)
    assert [r.at(f) for f in (0, 10, 20, 35, 50)] == [None, 0, 1, None, 2]
    assert r.neighbor(0, 1) == 0 and r.neighbor(0, -1) is None
    assert r.neighbor(35, 1) == 2 and r.neighbor(35, -1) == 1
    assert r.neighbor(25, -1) == 0 and r.neighbor(45, 1) is None


def test_salva_e_rilegge(tmp_path):
    video = tmp_path / "a.kinemetra.mp4"
    assert len(load_reps(video)) == 0
    r = RepList()
    r.add(1, 5)
    r.add(8, 30)
    assert save_reps(video, r).name == "a.kinemetra.reps.json"
    assert list(load_reps(video)) == list(r)
    assert len(load_reps(video, n_frames=20)) == 1     # video piu' corto: la rep fuori si scarta
    reps_path(video).write_text("{rotto", encoding="utf-8")
    with pytest.raises(ValueError):
        load_reps(video)


def test_sposta_i_bordi_fermandosi_alle_vicine():
    r = RepList()
    r.add(10, 20)
    r.add(30, 40)
    assert r.move(1, "start", 5, 100) == 20          # non entra nella precedente
    assert r.move(0, "end", 90, 100) == 20           # ne' nella successiva
    assert r.move(0, "start", 50, 100) == 19
    assert r.move(1, "end", 500, 100) == 99
