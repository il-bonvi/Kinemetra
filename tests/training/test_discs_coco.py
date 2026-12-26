import json

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from kinemetra.barbell.annotations import Annotations, save_annotations
from kinemetra.barbell.shapes import END, Disc, circle
from kinemetra.training.discs_coco import annotation, export_discs, videos_with_discs


def _video(path, ann):
    path.parent.mkdir(parents=True, exist_ok=True)
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30, (160, 120))
    for i in range(10):
        w.write(np.full((120, 160, 3), 20 * i, np.uint8))
    w.release()
    save_annotations(path, ann)


def _read(out):
    return {s: json.loads((out / s / "_annotations.coco.json").read_text()) for s in ("train", "valid")}


def test_only_checked_frames_split_by_video(tmp_path):
    ann = Annotations({1: [circle(60, 60, 20, follow=True), circle(150, 60, 20)],
                       3: [circle(60, 60, 20, follow=True, auto=True)],
                       5: [Disc(10, 10, kind=END, follow=True)]})
    for name in ("A", "B"):                               # stesso nome di file, cartelle diverse
        _video(tmp_path / "cat" / name / "v.kinemetra.mp4", ann)
    videos = videos_with_discs(tmp_path / "cat")
    out = tmp_path / "out"
    report = export_discs(videos, out)
    assert (report.videos, report.frames, report.discs, report.unchecked, report.val_videos) == (2, 2, 2, 2, 1)
    docs = _read(out)
    assert [len(docs[s]["images"]) for s in ("train", "valid")] == [1, 1]
    names = [docs[s]["images"][0]["file_name"] for s in ("train", "valid")]
    assert len(set(names)) == 2 and all((out / s / n).is_file() for s, n in zip(("train", "valid"), names))
    (first,) = docs["train"]["annotations"]                # il disco lontano (150, 60) si ignora
    assert first["bbox"] == [40, 40, 40, 40] and first["keypoints"] == [60, 60, 2]
    assert annotation(circle(150, 60, 20, follow=True), 160, 120)["bbox"] == [130, 40, 30, 40]   # tagliato

    (out / "train" / "mia.jpg").write_bytes(b"x")
    export_discs(videos[:1], out)                         # rifare non lascia immagini vecchie
    assert len(list(out.rglob("*.jpg"))) == 2 and (out / "train" / "mia.jpg").is_file()


def test_old_layout_removed(tmp_path):
    out = tmp_path / "out"
    (out / "images" / "val").mkdir(parents=True)
    (out / "annotations").mkdir()
    (out / "images" / "val" / "a.jpg").write_bytes(b"x")
    (out / "annotations" / "val.json").write_text(json.dumps({"images": [{"file_name": "a.jpg"}]}))
    export_discs([], out)
    assert not (out / "images").exists() and not (out / "annotations").exists()
