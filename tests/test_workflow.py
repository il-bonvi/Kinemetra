import numpy as np

from kinemetra.angles import AngleResult
from kinemetra.workflow import summarize, write_csv


def _res():
    v = np.array([np.nan, 10.0, 90.0, 40.0])
    bad = np.array([False, False, True, False])
    return AngleResult({"knee": v, "hip": np.full(4, np.nan), "ankle": np.array([5.0, 6, 7, 8])},
                       {"knee": bad, "hip": np.ones(4, bool), "ankle": np.ones(4, bool)}, 1, ("right",), False)


def test_summarize_ignores_unreliable_and_flags_fallback():
    s = summarize(_res())
    assert (s["knee"].minimum, s["knee"].maximum, s["knee"].reliable) == (10.0, 40.0, True)
    assert s["hip"] is None
    assert s["ankle"].maximum == 8.0 and not s["ankle"].reliable


def test_write_csv(tmp_path):
    out = write_csv(tmp_path / "a.csv", _res(), 25.0)
    lines = out.read_text().splitlines()
    assert lines[0] == "frame,time_s,knee,hip,ankle,knee_unreliable,hip_unreliable,ankle_unreliable"
    assert lines[2].startswith("1,0.0400,10.00,,6.00,0,1,1")


def test_pose_is_stale(tmp_path):
    import json

    from kinemetra.workflow import pose_is_stale

    video = tmp_path / "v.kinemetra.mp4"
    assert not pose_is_stale(video, "balanced")                      # nessuna cache
    js = video.with_suffix(".json")
    js.write_text(json.dumps({"model": "rtmpose-halpe26-balanced"}), encoding="utf-8")
    assert not pose_is_stale(video, "balanced")
    assert pose_is_stale(video, "performance")
    js.write_text("non json", encoding="utf-8")
    assert not pose_is_stale(video, "performance")                   # cache illeggibile: non decide
