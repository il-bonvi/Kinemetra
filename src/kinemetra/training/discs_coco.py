"""Dataset COCO dei dischi disegnati a mano, per addestrare il rilevatore.

Si annota solo il disco vicino (quello seguito, rosa): gli altri dischi si ignorano.
Entrano solo i frame disegnati o confermati: quelli con un disco `auto` (seguito e non controllato)
restano fuori. Il riquadro viene dall'ellisse, il punto `centro` è il suo centro. Le estremità senza
disco non hanno un riquadro e non entrano. Addestramento e verifica sono separati per video, mai per
frame: frame vicini sono quasi uguali e falserebbero la verifica. La disposizione è quella che RF-DETR
legge (COCO «Roboflow»): immagini e annotazioni nella stessa cartella.

    {train,valid}/<video>_<codice>_f000123.jpg
    {train,valid}/_annotations.coco.json
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from kinemetra.barbell.annotations import load_annotations
from kinemetra.barbell.shapes import PLATE, Disc

CATEGORY = {"id": 1, "name": "disco", "supercategory": "attrezzo", "keypoints": ["centro"], "skeleton": []}
SPLITS = ("train", "valid")
ANNOTATIONS = "_annotations.coco.json"
VAL_EVERY = 5                  # circa un video su cinque per la verifica
SUFFIX = ".discs.json"


@dataclass
class Report:
    videos: int = 0
    frames: int = 0
    discs: int = 0
    val_videos: int = 0
    unchecked: int = 0         # frame lasciati fuori perché seguiti e non confermati
    problems: list[str] = field(default_factory=list)


def videos_with_discs(*roots: str | Path) -> list[Path]:
    """I video (anche nelle sottocartelle) che hanno dischi disegnati."""
    found = set()
    for root in roots:
        for path in Path(root).rglob("*" + SUFFIX):
            video = path.with_name(path.name[: -len(SUFFIX)] + ".mp4")
            if video.is_file():
                found.add(video.resolve())
    return sorted(found)


def _code(video: Path) -> str:
    # dipende da cartella e nome: video omonimi di atleti diversi non si sovrascrivono
    return hashlib.sha1("/".join(video.parts[-3:]).encode("utf-8")).hexdigest()[:8]


def _split(videos: list[Path]) -> dict[Path, str]:
    """Stabile: aggiungendo video, quelli già divisi quasi sempre restano dove sono."""
    out = {v: "valid" if int(_code(v), 16) % VAL_EVERY == 0 else "train" for v in videos}
    if len(videos) > 1 and len(set(out.values())) == 1:
        out[min(videos, key=_code)] = "valid" if "train" in out.values() else "train"
    return out


def annotation(disc: Disc, width: int, height: int) -> dict | None:
    """Riquadro e centro di un disco, ritagliati sull'immagine; None se non c'è nulla da segnare."""
    if not disc.follow or disc.kind != PLATE or disc.a <= 0:
        return None
    x1, y1, x2, y2 = disc.box()
    x1, y1, x2, y2 = max(0.0, x1), max(0.0, y1), min(float(width), x2), min(float(height), y2)
    if x2 - x1 < 2 or y2 - y1 < 2:
        return None
    inside = 0 <= disc.cx < width and 0 <= disc.cy < height
    return {"category_id": 1, "iscrowd": 0, "area": round((x2 - x1) * (y2 - y1), 1),
            "bbox": [round(v, 2) for v in (x1, y1, x2 - x1, y2 - y1)],
            "keypoints": [round(disc.cx, 2), round(disc.cy, 2), 2] if inside else [0, 0, 0],
            "num_keypoints": int(inside),
            "ellipse": [round(v, 2) for v in (disc.cx, disc.cy, disc.a, disc.b, disc.angle)]}


def _remove_listed(annotations: Path, images: Path) -> bool:
    try:
        listed = json.loads(annotations.read_text(encoding="utf-8"))["images"]
    except (OSError, ValueError, KeyError):
        return False
    for image in listed:
        (images / Path(image["file_name"]).name).unlink(missing_ok=True)
    return True


def _remove_previous(out: Path) -> None:
    """Toglie solo ciò che ha scritto un export precedente, anche con la vecchia disposizione."""
    for split in SPLITS:
        _remove_listed(out / split / ANNOTATIONS, out / split)
    for split in ("train", "val"):                 # vecchia: images/<split> e annotations/<split>.json
        old = out / "annotations" / f"{split}.json"
        if _remove_listed(old, out / "images" / split):
            old.unlink()
    for folder in (out / "images" / "train", out / "images" / "val", out / "images", out / "annotations"):
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def export_discs(videos: list[Path], out_dir: str | Path,
                 progress: Callable[[int, int], bool] | None = None) -> Report:
    """Scrive il dataset in `out_dir`. `progress(fatti, totale)` restituisce False per fermare."""
    from kinemetra.ingest.frames import _cv2, iter_frames

    cv2, out, report = _cv2(), Path(out_dir), Report()
    _remove_previous(out)
    wanted: dict[Path, dict[int, list[Disc]]] = {}
    for video in videos:
        try:
            frames = load_annotations(video).frames
        except ValueError as exc:
            report.problems.append(str(exc))
            continue
        checked = {i: d for i, d in frames.items() if not any(x.auto for x in d)}
        report.unchecked += len(frames) - len(checked)
        if checked:
            wanted[video] = checked
    split_of = _split(list(wanted))
    docs = {s: {"images": [], "annotations": [], "categories": [CATEGORY]} for s in SPLITS}
    for split in SPLITS:
        (out / split).mkdir(parents=True, exist_ok=True)
    for done, (video, frames) in enumerate(wanted.items()):
        if progress is not None and not progress(done, len(wanted)):
            break
        split, pending, used = split_of[video], dict(frames), 0
        doc, stem = docs[split], video.name.removesuffix(".mp4").removesuffix(".kinemetra")
        try:
            for i, frame in enumerate(iter_frames(video)):
                discs = pending.pop(i, None)
                if discs is not None:
                    height, width = frame.shape[:2]
                    marks = [m for m in (annotation(d, width, height) for d in discs) if m]
                    if marks:
                        name = f"{stem}_{_code(video)}_f{i:06d}.jpg"
                        ok, data = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
                        if not ok:
                            raise OSError("immagine non codificata")
                        data.tofile(str(out / split / name))   # regge i percorsi con accenti
                        image_id = len(doc["images"]) + 1
                        doc["images"].append({"id": image_id, "file_name": name, "width": width,
                                              "height": height, "video": video.name, "frame": i})
                        for mark in marks:
                            doc["annotations"].append({"id": len(doc["annotations"]) + 1,
                                                       "image_id": image_id, **mark})
                        used += 1
                        report.discs += len(marks)
                if not pending:
                    break
        except (OSError, RuntimeError, ValueError) as exc:
            report.problems.append(f"{video.name}: {exc}")
        report.frames += used
        report.videos += used > 0
        report.val_videos += used > 0 and split == "valid"
    for split, doc in docs.items():
        (out / split / ANNOTATIONS).write_text(json.dumps(doc), encoding="utf-8")
    return report
