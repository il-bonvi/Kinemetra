import numpy as np
import pytest

from kinemetra.compare import (Lift, align, angular_velocity, auto_keyframes, compare_metrics,
                               lift_metrics, write_comparison_csv)


def squat(fps, dur, bottom, name, lo=70.0, hi=175.0):
    """Angolo del ginocchio (interno): in piedi hi, fondo lo a `bottom` (0-1 della durata)."""
    n = int(dur * fps) + 1
    t = np.linspace(0, 1, n)
    down = np.where(t < bottom, 0.5 * (1 - np.cos(np.pi * t / bottom)), 0)
    up = np.where(t >= bottom, 0.5 * (1 - np.cos(np.pi * (1 - t) / (1 - bottom))), 0)
    knee = hi - (hi - lo) * (down + up)
    return Lift(name, fps, {"knee": knee, "hip": knee * 0.5}, {"knee": np.zeros(n, bool),
                "hip": np.zeros(n, bool)}, 0, n - 1)


def test_auto_keyframes_finds_bottom():
    a = squat(25, 2.0, 0.4, "A")
    (k,) = auto_keyframes(a.values["knee"], a.start, a.end, polarity="min")
    assert abs(k - round(0.4 * (a.n_frames - 1))) <= 1
    assert auto_keyframes(a.values["knee"], a.start, a.end, polarity="max") == []  # estremi esclusi


def test_auto_keyframes_n_most_prominent_sorted_and_noise_ignored():
    t = np.linspace(0, 1, 400)
    v = 100 + 40 * np.sin(2 * np.pi * 2 * t) + 0.5 * np.sin(2 * np.pi * 60 * t)  # due onde + rumore
    ks = auto_keyframes(v, 0, 399, polarity="both", n=3)
    assert ks == sorted(ks) and len(ks) == 3
    assert auto_keyframes(np.full(50, 90.0), 0, 49) == []


def test_keys_alignment_puts_bottoms_at_same_x():
    a, b = squat(25, 2.0, 0.3, "A"), squat(60, 3.5, 0.6, "B")
    a.keys = auto_keyframes(a.values["knee"], a.start, a.end)
    b.keys = auto_keyframes(b.values["knee"], b.start, b.end)
    al = align(a, b, "keys")
    assert al.x[0] == 0 and al.x[-1] == 100 and len(al.bounds) == 3
    xa, xb = al.x[np.nanargmin(al.a["knee"])], al.x[np.nanargmin(al.b["knee"])]
    assert abs(xa - xb) < 0.5 and abs(xa - al.bounds[1]) < 0.5
    # senza punti chiave il fondo cade in punti diversi
    lin = align(a, b, "linear")
    assert abs(lin.x[np.nanargmin(lin.a["knee"])] - lin.x[np.nanargmin(lin.b["knee"])]) > 20


def test_keys_mismatch_and_invalid_keys_raise():
    a, b = squat(25, 2.0, 0.3, "A"), squat(25, 2.0, 0.5, "B")
    a.keys = [20]
    with pytest.raises(ValueError, match="punti chiave"):
        align(a, b, "keys")
    b.keys = [0]  # coincide con l'inizio
    with pytest.raises(ValueError, match="dentro l'intervallo"):
        align(a, b, "keys")
    b.keys = [30]
    b.start, b.end = 10, 5
    with pytest.raises(ValueError, match="intervallo"):
        align(a, b, "linear")


def test_real_time_mode_is_nan_after_the_shorter_lift_ends():
    a, b = squat(25, 1.0, 0.5, "A"), squat(25, 2.0, 0.5, "B")
    al = align(a, b, "real")
    assert al.xlabel == "tempo (s)" and al.x[-1] == pytest.approx(2.0)
    assert np.isnan(al.a["knee"][-1]) and np.isfinite(al.b["knee"][-1])
    assert np.isfinite(al.a["knee"][0])


def test_velocity_real_vs_normalized():
    a, b = squat(25, 2.0, 0.5, "A"), squat(25, 4.0, 0.5, "B")  # B lenta il doppio
    al = align(a, b, "linear")
    i = np.nanargmax(np.abs(al.va["knee"]))
    assert np.nanmax(np.abs(al.va["knee"])) == pytest.approx(2 * np.nanmax(np.abs(al.vb["knee"])), rel=0.05)
    na = al.velocity(al.a["knee"], al.va["knee"], True)
    nb = al.velocity(al.b["knee"], al.vb["knee"], True)
    assert np.nanmax(np.abs(na)) == pytest.approx(np.nanmax(np.abs(nb)), rel=0.05)  # tempo normalizzato
    assert al.velocity(al.a["knee"], al.va["knee"], False) is al.va["knee"] and i >= 0


def test_unreliable_flag_travels_with_samples():
    a, b = squat(25, 2.0, 0.5, "A"), squat(25, 2.0, 0.5, "B")
    a.unreliable["knee"][10:20] = True
    al = align(a, b, "linear")
    assert al.unreliable_a["knee"].any() and not al.unreliable_b["knee"].any()


def test_metrics_and_csv(tmp_path):
    a, b = squat(25, 2.0, 0.4, "A", lo=70), squat(30, 3.0, 0.4, "B", lo=90)
    a.keys, b.keys = [20], [36]
    rows = {n: (x, y) for n, x, y in compare_metrics(a, b)}
    assert rows["Durata (s)"] == pytest.approx((2.0, 3.0))
    assert rows["Fase 1 (s)"] == pytest.approx((20 / 25, 36 / 30))
    assert rows["knee min (°)"] == pytest.approx((70, 90), abs=0.5)
    assert rows["knee escursione (°)"][0] > rows["knee escursione (°)"][1]
    assert lift_metrics(a)["knee velocità di picco (°/s)"] > 0
    out = write_comparison_csv(tmp_path / "c.csv", align(a, b, "keys"), "A", "B")
    lines = out.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("alzata (%),knee_A,knee_B,knee_diff") and len(lines) == 502


def test_angular_velocity_units():
    v = np.arange(0, 50, 2.0)  # 2 gradi per frame
    assert angular_velocity(v, 25)[5] == pytest.approx(50.0)


def test_difference_is_b_minus_a_and_peak_ignores_unreliable():
    from kinemetra.compare import difference

    a, b = squat(30, 2.0, 0.5, "A"), squat(30, 2.0, 0.5, "B", lo=90.0)
    al = align(a, b, "linear")
    diff, unreliable, peak = difference(al, "knee")
    np.testing.assert_allclose(diff, al.b["knee"] - al.a["knee"])
    assert not unreliable.any() and peak == int(np.argmax(np.abs(diff)))
    al.unreliable_b["knee"][peak - 3:peak + 4] = True
    _, unreliable, other = difference(al, "knee")
    assert unreliable[peak] and abs(other - peak) > 3
    al.unreliable_a["knee"][:] = True
    assert difference(al, "knee")[2] is None
