import os
import shutil

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
cv2 = pytest.importorskip("cv2")

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                  reason="ffmpeg/ffprobe non installati")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kinemetra.export.annotated import ExportOptions, OverlayData, export_annotated, output_size  # noqa: E402
from kinemetra.pose.skeleton import INDEX, N_POINTS  # noqa: E402
from kinemetra.ui.angle_overlay import AngleLabel  # noqa: E402
from kinemetra.ui.overlay_style import OverlayStyle  # noqa: E402

N, W, H = 50, 160, 120


def _data():
    pts = np.full((N, N_POINTS, 2), np.nan)
    for n in ("hip", "knee", "ankle", "shoulder"):
        pts[:, INDEX[f"r_{n}"]] = {"hip": (80, 50), "knee": (95, 75), "ankle": (80, 100),
                                   "shoulder": (80, 20)}[n]
    bad = np.zeros((N, N_POINTS), bool)
    lab = lambda i: [AngleLabel("joint", ((80, 50), (95, 75), (80, 100)), "120°", "#4ea8ff")]  # noqa: E731
    path = np.column_stack([np.full(N, 40.0), 30 + np.arange(N) * 1.0])
    return OverlayData(pts, bad, lab, path, np.full(N, 20.0))


def _frames(path):
    cap = cv2.VideoCapture(str(path))
    out = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        out.append(f)
    return out


def test_output_size_even_and_capped():
    assert output_size(1920, 1080, None) == (1920, 1080)
    assert output_size(1920, 1080, 720) == (1280, 720)
    assert output_size(161, 121, None) == (160, 120)
    assert output_size(640, 360, 1080) == (640, 360)


@needs_ffmpeg
@pytest.mark.parametrize("mode,width", [("overlay", W), ("black", W), ("side", 2 * W)])
def test_export_modes(clip, tmp_path, mode, width):
    QApplication.instance() or QApplication([])
    out = export_annotated(clip, tmp_path / "o.mp4", 25.0, N, (W, H), _data(),
                           ExportOptions(mode=mode, start=5, end=24))
    fr = _frames(out)
    assert len(fr) == 20 and fr[0].shape[:2] == (H, width)
    if mode == "black":
        assert fr[3].max() > 100                       # c'e' qualcosa di disegnato...
        assert (fr[3][:5, :5] < 20).all()              # ...su sfondo nero
    if mode == "side":
        src = _frames(clip)[5]
        assert np.abs(fr[0][:, :W].astype(int) - src.astype(int)).mean() < 12   # sinistra = originale
        assert fr[0][:, W:].max() > 100                                         # destra = scheletro


@needs_ffmpeg
def test_export_overlay_changes_pixels_and_respects_options(clip, tmp_path):
    QApplication.instance() or QApplication([])
    on = _frames(export_annotated(clip, tmp_path / "a.mp4", 25.0, N, (W, H), _data(),
                                  ExportOptions(start=0, end=9, max_height=60)))
    off = _frames(export_annotated(clip, tmp_path / "b.mp4", 25.0, N, (W, H), _data(),
                                   ExportOptions(start=0, end=9, max_height=60, skeleton=False,
                                                 angles=False, bar=False)))
    assert on[0].shape[:2] == (60, 80)
    assert np.abs(on[0].astype(int) - off[0].astype(int)).mean() > 0.3
    with pytest.raises(ValueError):
        export_annotated(clip, tmp_path / "c.mp4", 25.0, N, (W, H), _data(), ExportOptions(start=30, end=10))


@needs_ffmpeg
def test_skeleton_side_only_right_or_left(clip, tmp_path):
    QApplication.instance() or QApplication([])
    base = dict(mode="black", start=0, end=4, angles=False, bar=False)
    drawn = {}
    for side in (None, "right", "left"):   # i punti dei dati di prova sono tutti del lato destro
        fr = _frames(export_annotated(clip, tmp_path / f"{side}.mp4", 25.0, N, (W, H), _data(),
                                      ExportOptions(style=OverlayStyle(side=side), **base)))
        drawn[side] = int((fr[2] > 60).sum())
    assert drawn[None] > 100 and drawn["right"] > 100
    assert abs(drawn[None] - drawn["right"]) < 0.1 * drawn[None]
    assert drawn["left"] < 0.1 * drawn[None]


def test_play_rates():
    from kinemetra.export.annotated import play_rates
    assert play_rates(60, 1.0) == (60, 60)
    assert play_rates(240, 0.25) == (60, 60)          # gia' fluido: nessuna ripetizione
    assert play_rates(60, 0.25) == (15, 30)           # ogni frame due volte
    assert play_rates(60, 0.1) == (6, 30)             # cinque volte
    with pytest.raises(ValueError):
        play_rates(60, 0)


@needs_ffmpeg
def test_export_slow_motion_lasts_longer(clip, tmp_path):
    QApplication.instance() or QApplication([])
    out = export_annotated(clip, tmp_path / "s.mp4", 25.0, N, (W, H), _data(),
                           ExportOptions(start=0, end=19, slow=0.5))   # 20 frame = 0,8 s -> 1,6 s
    cap = cv2.VideoCapture(str(out))
    n, fps = cap.get(cv2.CAP_PROP_FRAME_COUNT), cap.get(cv2.CAP_PROP_FPS)
    assert abs(n / fps - 1.6) < 0.1 and fps >= 24


@needs_ffmpeg
def test_parts_uncertain_and_palette_change_the_drawing(clip, tmp_path):
    QApplication.instance() or QApplication([])
    base = dict(mode="black", start=0, end=2, angles=False, bar=False)

    def drawn(**kw):
        fr = _frames(export_annotated(clip, tmp_path / "x.mp4", 25.0, N, (W, H), _data(),
                                      ExportOptions(style=OverlayStyle(**kw), **base)))
        return fr[1]

    full = drawn()
    no_legs = drawn(parts=frozenset({"head", "torso", "arms", "forearms", "feet"}))
    assert (full > 60).sum() > (no_legs > 60).sum() * 1.5          # le gambe sono quasi tutto
    thick = drawn(bone_width=6.0)
    assert (thick > 60).sum() > (full > 60).sum()
    assert not (drawn(show_points=False) == full).all()
    white = drawn(palette="Bianco")
    assert abs(int(white[..., 0].sum()) - int(white[..., 2].sum())) < 0.05 * white.sum()   # niente colore
    assert abs(int(full[..., 0].sum()) - int(full[..., 2].sum())) > 0.05 * full.sum()      # lati colorati


def test_style_rules_in_paint():
    st = OverlayStyle(side="left", parts=frozenset({"legs", "feet"}), hide_distal_uncertain=True)
    assert st.hides_side("r_knee") and not st.hides_side("l_knee") and not st.hides_side("neck")
    assert st.hides_uncertain("feet") and not st.hides_uncertain("legs")
    assert OverlayStyle(uncertain="hidden").hides_uncertain("legs")


@needs_ffmpeg
def test_far_side_only_in_ranges_per_frame(clip, tmp_path):
    QApplication.instance() or QApplication([])
    d = _data()
    pts = d.points.copy()
    for n in ("hip", "knee", "ankle", "shoulder"):          # lato sinistro = lontano (vicino = destro)
        pts[:, INDEX[f"l_{n}"]] = pts[:, INDEX[f"r_{n}"]] + (30, 0)
    d = OverlayData(points=pts, unreliable=d.unreliable)
    st = OverlayStyle(far_mode="ranges", far_ranges=((3, 5),))
    d.style_for = lambda i: st.at_frame(i, "right")
    fr = _frames(export_annotated(clip, tmp_path / "f.mp4", 25.0, N, (W, H), d,
                                  ExportOptions(mode="black", start=0, end=7, angles=False, bar=False,
                                                style=st)))
    amount = [int((f > 60).sum()) for f in fr]
    assert amount[4] > 1.5 * amount[1] and amount[4] > 1.5 * amount[7]    # lato lontano solo nei frame 3-5


@needs_ffmpeg
def test_custom_and_point_colors_are_used(clip, tmp_path):
    QApplication.instance() or QApplication([])
    st = OverlayStyle(palette="Personalizzata", custom=("#00ff00", "#00ff00", "#00ff00"),
                      point_mode="single", point_color="#ff0000")
    fr = _frames(export_annotated(clip, tmp_path / "c.mp4", 25.0, N, (W, H), _data(),
                                  ExportOptions(mode="black", start=0, end=2, angles=False, bar=False,
                                                style=st)))[1]
    b, g, r = (fr[..., k].astype(int) for k in range(3))
    assert (g > 150).sum() > 20 and (r > 150).sum() > 5        # linee verdi, punti rossi


@needs_ffmpeg
def test_export_bar_off_growing_and_inside_reps(clip, tmp_path):
    QApplication.instance() or QApplication([])
    d = _data()
    d.bar_spans = [(0, 29)]

    def pink(**kw):
        fr = _frames(export_annotated(clip, tmp_path / "b.mp4", 25.0, N, (W, H), d,
                                      ExportOptions(mode="black", skeleton=False, angles=False,
                                                    style=OverlayStyle(bar_stroke="solid", **kw))))
        return [int(((f[..., 2] > 120) & (f[..., 1] < 120)).sum()) for f in fr]

    assert max(pink()) == 0                                    # di base spenta
    grow = pink(bar_path="grow")
    assert grow[2] < grow[25] and grow[40] == 0                # cresce; fuori dalla rep niente
    full = pink(bar_path="full")
    assert full[2] > grow[2] and abs(full[2] - full[25]) < 10
    assert pink(bar_disc=True)[10] > 0
    assert pink(bar_path="full", bar_disc=True)[10] > full[10]
