"""Export dei frame confermati in formato COCO keypoints (per l'addestramento della posa).

Solo i frame `confirmed`. I punti sono quelli del modello con le correzioni sopra, NON filtrati
(il filtro cambierebbe la posizione che hai guardato). Visibilità COCO di ogni punto:
2 = visibile · 1 = nascosto, posizionato a stima («nascosto» nell'editor) · 0 = non disponibile.

Risultato nella cartella scelta:
    images/<video>_f000123.jpg      frame a piena risoluzione (numero di frame da 0)
    annotations/<video>.json        COCO: un'immagine e un'annotazione per frame confermato
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from kinemetra.corrections import CONFIRMED, Corrections
from kinemetra.pose.skeleton import HALPE26, INDEX, MEASURED

CATEGORY = {
    "id": 1, "name": "person", "supercategory": "person",
    "keypoints": list(MEASURED),
    "halpe26_index": [HALPE26[n] for n in MEASURED],      # per tornare allo schema del modello
}
_PAD = 0.1   # margine del riquadro ricavato dai punti, quando manca quello dell'atleta


def build_annotations(video_stem: str, size: tuple[int, int], points: np.ndarray, boxes: np.ndarray,
                      status: np.ndarray, corr: Corrections) -> tuple[list[dict], list[dict]]:
    """(immagini, annotazioni) COCO dei frame confermati. `points` = punti già corretti (non filtrati)."""
    width, height = size
    images, annotations = [], []
    for frame in corr.frames(CONFIRMED):
        if frame >= len(points) or (frame < len(status) and status[frame] == 0):
            continue
        kp, count = [], 0
        for name in MEASURED:
            x, y = (float(v) for v in points[frame, INDEX[name], :2])
            if not (np.isfinite(x) and np.isfinite(y)):
                kp += [0, 0, 0]
                continue
            kp += [round(x, 2), round(y, 2), 1 if corr.is_occluded(frame, name) else 2]
            count += 1
        if count == 0:
            continue
        xs, ys = kp[0::3], kp[1::3]
        vis = [(x, y) for x, y, v in zip(xs, ys, kp[2::3]) if v]
        box = [float(v) for v in boxes[frame]] if frame < len(boxes) else [np.nan] * 4
        if not np.all(np.isfinite(box)):
            px, py = [p[0] for p in vis], [p[1] for p in vis]
            mx, my = (max(px) - min(px)) * _PAD, (max(py) - min(py)) * _PAD
            box = [min(px) - mx, min(py) - my, max(px) + mx, max(py) + my]
        x1, y1 = max(0.0, box[0]), max(0.0, box[1])
        x2, y2 = min(float(width), box[2]), min(float(height), box[3])
        images.append({"id": frame, "file_name": f"images/{video_stem}_f{frame:06d}.jpg",
                       "width": width, "height": height, "frame": frame})
        annotations.append({"id": frame, "image_id": frame, "category_id": 1, "keypoints": kp,
                            "num_keypoints": count, "bbox": [round(x1, 1), round(y1, 1),
                                                             round(x2 - x1, 1), round(y2 - y1, 1)],
                            "area": round((x2 - x1) * (y2 - y1), 1), "iscrowd": 0})
    return images, annotations


def export_coco(video: str | Path, out_dir: str | Path) -> int:
    """Scrive immagini e annotazioni dei frame confermati di `video`. Restituisce quanti frame."""
    from kinemetra.corrections import load_corrections
    from kinemetra.ingest.frames import _cv2, iter_frames
    from kinemetra.io import load_cache

    video, out = Path(video), Path(out_dir)
    raw, track, meta = load_cache(video)
    corr = load_corrections(video)
    if corr is None:
        return 0
    points = corr.apply(raw)
    stem = video.name.removesuffix(".mp4").removesuffix(".kinemetra")
    cap = _cv2().VideoCapture(str(video))
    size = (int(cap.get(_cv2().CAP_PROP_FRAME_WIDTH)), int(cap.get(_cv2().CAP_PROP_FRAME_HEIGHT)))
    cap.release()
    images, annotations = build_annotations(stem, size, points, track.boxes, track.status, corr)
    if not images:
        return 0
    (out / "images").mkdir(parents=True, exist_ok=True)
    (out / "annotations").mkdir(parents=True, exist_ok=True)
    wanted = {im["frame"]: out / im["file_name"] for im in images}
    cv2 = _cv2()
    for i, frame in enumerate(iter_frames(video)):
        if i in wanted:
            cv2.imwrite(str(wanted.pop(i)), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
            if not wanted:
                break
    doc = {"info": {"description": "Kinemetra: frame confermati a mano", "video": video.name,
                    "model": meta.model, "fps": meta.fps},
           "images": images, "annotations": annotations, "categories": [CATEGORY]}
    (out / "annotations" / f"{stem}.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return len(images)
