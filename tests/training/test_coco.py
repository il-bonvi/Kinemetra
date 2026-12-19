import json

import numpy as np
import pytest

from kinemetra.corrections import Corrections
from kinemetra.pose.skeleton import INDEX, MEASURED, N_POINTS
from kinemetra.training.coco import CATEGORY, build_annotations


def _points(n=6):
    pts = np.zeros((n, N_POINTS, 3), dtype=np.float32)
    pts[..., 0] = np.arange(N_POINTS)[None] + 10
    pts[..., 1] = 50
    pts[..., 2] = 0.9
    return pts


def _boxes(n=6):
    b = np.tile(np.array([5.0, 5.0, 90.0, 120.0]), (n, 1))
    b[4] = np.nan
    return b


def test_only_confirmed_frames_with_visibility():
    pts, c = _points(), Corrections()
    c.move(1, "l_ankle", (33.0, 44.0), (30, 50), occluded=True)
    c.confirm(1)
    c.confirm(2)
    c.move(3, "l_ankle", (1.0, 1.0), (30, 50))              # corretto ma non confermato: fuori
    pts = c.apply(pts)
    images, anns = build_annotations("v", (100, 130), pts, _boxes(), np.ones(6), c)
    assert [i["frame"] for i in images] == [1, 2]
    assert images[0]["file_name"] == "images/v_f000001.jpg"
    kp = anns[0]["keypoints"]
    i = MEASURED.index("l_ankle") * 3
    assert kp[i:i + 3] == [33.0, 44.0, 1]                    # nascosto -> 1
    assert kp[0 + 2] == 2 and anns[0]["num_keypoints"] == len(MEASURED)
    assert anns[0]["bbox"] == [5.0, 5.0, 85.0, 115.0]
    assert len(CATEGORY["keypoints"]) == len(CATEGORY["halpe26_index"]) == len(MEASURED)
    json.dumps(anns)


def test_missing_point_box_from_points_and_untracked_frame_skipped():
    pts, c = _points(), Corrections()
    pts[4, INDEX["nose"], :2] = np.nan
    for f in (4, 5):
        c.confirm(f)
    status = np.ones(6)
    status[5] = 0                                            # atleta non tracciato
    images, anns = build_annotations("v", (100, 130), pts, _boxes(), status, c)
    assert [i["frame"] for i in images] == [4]
    assert anns[0]["keypoints"][:3] == [0, 0, 0]
    assert anns[0]["num_keypoints"] == len(MEASURED) - 1
    x, y, w, h = anns[0]["bbox"]
    assert x < 11 and x + w > 10 + len(MEASURED) - 1 and h >= 0


def test_export_writes_images_and_json(tmp_path):
    import shutil
    import subprocess

    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg non disponibile")
    cv2 = pytest.importorskip("cv2")
    from kinemetra.corrections import save_corrections
    from kinemetra.io import CacheMeta, save_cache
    from kinemetra.tracking.tracker import Track
    from kinemetra.training import export_coco

    video = tmp_path / "gara.kinemetra.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=25:duration=0.4",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    n = 10
    save_cache(video, _points(n), Track(np.tile([5, 5, 150, 110], (n, 1)).astype(np.float32),
                                        np.ones(n, dtype=np.int8), 0),
               CacheMeta(fps=25.0, fps_fraction="25/1", n_frames=n, model="fake"))
    c = Corrections("fake")
    c.move(2, "l_ankle", (33.0, 44.0), (30, 50))
    c.confirm_range(range(2, 5))
    save_corrections(video, c)
    out = tmp_path / "dati"
    assert export_coco(video, out) == 3
    doc = json.loads((out / "annotations" / "gara.json").read_text())
    assert [i["frame"] for i in doc["images"]] == [2, 3, 4]
    img = cv2.imread(str(out / "images" / "gara_f000003.jpg"))
    assert img.shape[:2] == (120, 160)
    assert doc["annotations"][0]["keypoints"][MEASURED.index("l_ankle") * 3:][:2] == [33.0, 44.0]
