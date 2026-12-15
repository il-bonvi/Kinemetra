import numpy as np
import pytest

from kinemetra.barbell import Detection, Scale, bar_metrics, build_trajectory
from kinemetra.barbell.metrics import write_bar_csv
from kinemetra.barbell.run import detect_video
from kinemetra.barbell.scale import from_plate, from_reference

FPS = 60.0
D_PX = 90.0  # 450 mm -> 5 mm/px


def det(cx, cy, d=D_PX, label="plate", score=0.9):
    return Detection((cx - d / 2, cy - d / 2, cx + d / 2, cy + d / 2), score, label)


def lift_frames(n=120):
    """Disco: scende di 100 px (0,5 m) in 1 s, poi sale di 100 px in 1 s (moto sinusoidale)."""
    t = np.arange(n) / FPS
    y = 300 + 50 * (1 - np.cos(np.pi * t))
    # y cresce (verso il basso) da 300 a 400 in 1 s, poi risale a 300
    return [[det(500, float(v))] for v in y], y


def test_scale_from_plate_and_reference():
    s = from_plate([det(0, 0), det(1, 1), det(2, 2, d=92)])
    assert s.mm_per_px == pytest.approx(5.0, rel=0.02) and s.method == "plate"
    r = from_reference((0, 0), (0, 200), 1000)
    assert r.mm_per_px == pytest.approx(5.0)
    with pytest.raises(ValueError):
        from_reference((1, 1), (1, 1), 100)
    with pytest.raises(ValueError):
        Scale(0, "plate")
    with pytest.raises(ValueError):
        from_plate([])


def test_metrics_on_synthetic_lift():
    per_frame, _ = lift_frames()
    traj = build_trajectory(per_frame, 0, (500, 300), FPS)
    bm = bar_metrics(traj, Scale(5.0, "plate"))
    assert bm.range_m == pytest.approx(0.5, abs=0.01)
    assert bm.horizontal_m < 0.01
    assert bm.up_time_s == pytest.approx(1.0, abs=0.05)
    assert bm.up_mean_ms == pytest.approx(0.5, abs=0.05)
    # picco sinusoidale = pi/2 * media
    assert bm.up_peak_ms == pytest.approx(0.5 * np.pi / 2, rel=0.05)
    assert bm.down_peak_ms == pytest.approx(0.5 * np.pi / 2, rel=0.05)


def test_follows_clicked_object_among_distractors_and_fills_gaps():
    per_frame, y = lift_frames()
    for i in range(len(per_frame)):
        per_frame[i].append(det(100, 350, label="plate"))   # altro disco fermo
    per_frame[40] = [d for d in per_frame[40] if d.center[0] != 500]     # buco di 1 frame
    for i in (60, 61, 62):
        per_frame[i] = [d for d in per_frame[i] if d.center[0] != 500]   # buco di 3 frame
    traj = build_trajectory(per_frame, 10, (505, float(y[10])), FPS)
    assert traj.valid.all()
    assert np.nanmax(np.abs(traj.xy[:, 0] - 500)) < 1.0
    assert np.nanmax(np.abs(traj.xy[:, 1] - y)) < 1.5


def test_long_gap_stays_invalid_and_label_filter():
    per_frame, _ = lift_frames()
    for i in range(50, 80):
        per_frame[i] = []
    traj = build_trajectory(per_frame, 0, (500, 300), FPS, label="plate")
    assert not traj.valid[50:80].any() and traj.valid[:40].all() and traj.valid[90:].all()
    bm = bar_metrics(traj, Scale(5.0, "plate"))
    assert np.isnan(bm.vy[60])
    with pytest.raises(ValueError):
        build_trajectory(per_frame, 0, (500, 300), FPS, label="dumbbell")


def test_detect_video_and_csv(tmp_path):
    class Fake:
        name = "fake"

        def detect(self, frame):
            return [det(10, 10)]

    out = detect_video((np.zeros((4, 4, 3), np.uint8) for _ in range(3)), Fake())
    assert len(out) == 3 and out[0][0].label == "plate"
    per_frame, _ = lift_frames()
    bm = bar_metrics(build_trajectory(per_frame, 0, (500, 300), FPS), Scale(5.0, "plate"))
    p = tmp_path / "bar.csv"
    write_bar_csv(p, bm)
    lines = p.read_text().splitlines()
    assert lines[0].startswith("t_s,x_m") and len(lines) == 121


def test_pick_inside_near_and_far():
    from kinemetra.barbell.trajectory import pick
    a, b = det(100, 100), det(300, 100)
    assert pick([a, b], (110, 90)) is a
    assert pick([a, b], (300 + 50, 100)) is b          # fuori dal riquadro ma entro un diametro
    with pytest.raises(ValueError):
        pick([a, b], (200, 400))


def test_from_sizes():
    from kinemetra.barbell.scale import from_sizes
    assert from_sizes([90, np.nan, 0, 90], 450).mm_per_px == pytest.approx(5.0)
    with pytest.raises(ValueError):
        from_sizes([np.nan], 450)


def test_store_roundtrip_and_cache(tmp_path):
    from kinemetra.barbell.store import cache_path, load_detections, save_detections
    video = tmp_path / "x.kinemetra.mp4"
    frames = [[det(10, 10)], [], [det(20, 20, label="dumbbell", score=0.7)]]
    save_detections(video, frames, "m1")
    assert cache_path(video).name == "x.kinemetra.bar.json"
    back = load_detections(video, "m1")
    assert back == frames
    assert load_detections(video, "altro") is None
    cache_path(video).write_text("{rotto")
    assert load_detections(video) is None


def test_hough_finds_a_drawn_disc():
    cv2 = pytest.importorskip("cv2")
    from kinemetra.barbell.hough import HoughBackend
    img = np.full((360, 480, 3), 40, np.uint8)
    cv2.circle(img, (240, 180), 70, (230, 230, 230), -1)
    cv2.circle(img, (240, 180), 25, (90, 90, 90), -1)
    dets = HoughBackend().detect(img)
    assert dets, "nessun cerchio trovato"
    best = min(dets, key=lambda d: abs(d.center[0] - 240) + abs(d.center[1] - 180))
    assert abs(best.size - 140) < 14 and best.label == "plate"
    assert all(type(v) is float for d in dets for v in (*d.box, d.score))  # serializzabili in JSON
    from kinemetra.barbell.store import save_detections
    save_detections(__import__('tempfile').mkdtemp() + '/v.mp4', [dets], 'hough')


def _noisy_lift(seed=1):
    """Disco vero + molti cerchi falsi (taglie e posizioni a caso) in ogni frame, come con Hough."""
    rng = np.random.default_rng(seed)
    frames, y = lift_frames()
    for f in frames:
        for _ in range(6):
            f.append(det(rng.uniform(0, 640), rng.uniform(0, 480), d=rng.uniform(20, 250)))
    return frames, y


def test_false_circles_do_not_hijack_the_track():
    frames, y = _noisy_lift()
    traj = build_trajectory(frames, 0, (500, 300), FPS)
    assert np.nanmax(np.abs(traj.xy[:, 0] - 500)) < 3 and np.nanmax(np.abs(traj.xy[:, 1] - y)) < 4


def test_same_size_decoy_far_away_is_ignored_and_single_outlier_removed():
    frames, y = lift_frames()
    for i in (30, 31, 32):
        frames[i].append(det(520, y[i] + 30))                # sosia vicino ma a +30 px: oltre il salto
    frames[70] = [det(500, float(y[70]) + 15)]                # un punto sbagliato, ma plausibile
    traj = build_trajectory(frames, 0, (500, 300), FPS)
    assert np.nanmax(np.abs(traj.xy[:, 1] - y)) < 4


def test_track_is_lost_after_long_gap_instead_of_jumping_to_another_disc():
    frames, y = lift_frames()
    for i in range(40, 80):
        frames[i] = []
    for i in range(80, 120):
        frames[i] = [det(150, 350)]                           # un altro disco uguale, lontano
    traj = build_trajectory(frames, 0, (500, 300), FPS)
    assert not traj.valid[80:].any()
