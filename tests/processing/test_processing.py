import numpy as np
import pytest

from kinemetra.pose.skeleton import INDEX, N_POINTS, add_derived
from kinemetra.processing import process
from kinemetra.processing.filters import lowpass_zero_phase
from kinemetra.processing.gaps import fill_gaps, invalid_mask
from kinemetra.processing.sides import facing, near_side

FPS = 60.0


def make_clip(n=240, noise=0.0, seed=0):
    """Atleta rivolto a destra: moto sinusoidale a 1 Hz, lato sinistro vicino (conf alta)."""
    rng = np.random.default_rng(seed)
    t = np.arange(n) / FPS
    pts = np.zeros((n, N_POINTS, 3), dtype=np.float32)
    for name, i in INDEX.items():
        base_x = 300 + 10 * (i % 5)
        pts[:, i, 0] = base_x + 20 * np.sin(2 * np.pi * t) + rng.normal(0, noise, n)
        pts[:, i, 1] = 100 + 12 * i + 15 * np.cos(2 * np.pi * t) + rng.normal(0, noise, n)
        pts[:, i, 2] = 0.9 if name.startswith("l_") or "_" not in name else 0.4
    for s in "lr":  # punta a destra del tallone: rivolto a destra
        pts[:, INDEX[f"{s}_toe"], 0] = pts[:, INDEX[f"{s}_heel"], 0] + 30
    return pts


def test_gap_short_filled_long_kept():
    pts = make_clip(100)
    pts[:, :, 0] = np.arange(100)[:, None]  # moto lineare
    j = INDEX["l_knee"]
    pts[20:24, j, 2] = 0.05   # 4 frame
    pts[50:80, j, 2] = 0.05   # 30 frame
    bad = invalid_mask(pts, 0.3)
    out, still = fill_gaps(pts, bad, max_gap=6)
    assert not still[20:24, j].any() and np.allclose(out[20:24, j, 0], np.arange(20, 24))
    assert still[50:80, j].all()


def test_gap_at_edges_not_filled():
    pts = make_clip(50)
    pts[:5, INDEX["nose"], 2] = 0.0
    _, still = fill_gaps(pts, invalid_mask(pts, 0.3), max_gap=10)
    assert still[:5, INDEX["nose"]].all()


def test_filter_reduces_noise_without_lag():
    clean = make_clip(480, 0.0)
    noisy = make_clip(480, 3.0)
    valid = np.ones(noisy.shape[:2], dtype=bool)
    f = lowpass_zero_phase(noisy, valid, FPS, 5.0)
    err_raw = np.abs(noisy[:, :, 0] - clean[:, :, 0])[60:-60].mean()
    err_f = np.abs(f[:, :, 0] - clean[:, :, 0])[60:-60].mean()
    assert err_f < err_raw / 2
    # fase zero: un segnale pulito (1 Hz) passa senza ritardo ne' perdita di picco
    fc = lowpass_zero_phase(clean, valid, FPS, 5.0)
    j = INDEX["l_hip"]
    assert int(np.argmax(fc[100:160, j, 0])) == int(np.argmax(clean[100:160, j, 0]))
    assert np.abs(fc[60:-60] - clean[60:-60]).max() < 0.5


def test_filter_invalid_cutoff_and_short_segments():
    pts = make_clip(100)
    valid = np.ones(pts.shape[:2], dtype=bool)
    with pytest.raises(ValueError):
        lowpass_zero_phase(pts, valid, FPS, 40.0)
    valid[:, 0] = False
    valid[3:10, 0] = True  # tratto di 7 frame: troppo corto, resta grezzo
    out = lowpass_zero_phase(pts, valid, FPS, 5.0)
    assert np.array_equal(out[:, 0], pts[:, 0])


def test_near_side_and_facing():
    pts = make_clip()
    assert near_side(pts) == "left"
    assert facing(pts, "left") == 1
    pts[:, :, 0] = 1000 - pts[:, :, 0]  # specchio: rivolto a sinistra
    assert facing(pts, "left") == -1


def test_near_side_right():
    pts = make_clip()
    pts[:, :, 2] = 1 - pts[:, :, 2]
    assert near_side(pts) == "right"


def test_process_end_to_end_keeps_derived_consistent():
    raw = make_clip(300, 2.0)
    raw[:, INDEX["hip_center"]] = np.nan  # ricalcolato dopo il filtro
    j = INDEX["l_wrist"]
    raw[100:103, j, 2] = 0.0
    raw[100:103, j, :2] += 500  # misura sballata nel buco
    res = process(raw, FPS)
    assert res.side == "left" and res.facing == 1
    assert res.filled[100:103, j].all() and not res.unreliable[100:103, j].any()
    assert abs(res.points[101, j, 0] - raw[99, j, 0]) < 40  # non il valore sballato
    hc = res.points[150, INDEX["hip_center"], :2]
    expect = (res.points[150, INDEX["l_hip"], :2] + res.points[150, INDEX["r_hip"], :2]) / 2
    assert np.allclose(hc, expect, atol=1e-3)
    assert np.array_equal(res.raw, raw.astype(np.float32), equal_nan=True)


def test_process_handles_untracked_frames():
    raw = make_clip(300, 1.0)
    raw[:40, :, :2] = np.nan
    raw[:40, :, 2] = 0
    res = process(raw, FPS)
    assert np.isnan(res.points[:40, :, 0]).all() and res.unreliable[:40].all()
    assert not np.isnan(res.points[100:, :17, 0]).any()


def test_points_outside_or_on_border_are_unreliable():
    raw = make_clip(300, 0.5)
    j = INDEX["l_knee"]
    raw[100:130, j, 0] = 799.5  # sul bordo destro (larghezza 800) con confidenza alta
    res = process(raw, FPS, frame_size=(800, 600))
    assert res.unreliable[100:130, j].all() and not res.filled[100:130, j].any()
    assert not res.unreliable[200:, j].any()
    res_no = process(raw, FPS)  # senza dimensioni il controllo non c'e'
    assert not res_no.unreliable[100:130, j].any()


def test_track_status_and_cut_boxes_make_frames_unreliable():
    from kinemetra.tracking.tracker import Track

    n = 300
    raw = make_clip(n, 0.5)
    boxes = np.tile([100.0, 50.0, 300.0, 500.0], (n, 1))
    status = np.ones(n, dtype=np.int8)
    status[200:230] = 2          # riquadro stimato: posa inventata
    boxes[100:120, 2] = 799.0    # riquadro che tocca il bordo destro
    res = process(raw, FPS, frame_size=(800, 600), track=Track(boxes, status, 0))
    assert res.unreliable[200:230, :17].all() and res.unreliable[100:120, :17].all()
    assert not res.unreliable[20:90, :17].any() and not res.unreliable[240:, :17].any()
