"""«Tieni solo i tagli»: ogni clip diventa un'alzata del catalogo, poi la cartella di partenza si butta.

Nessuna dipendenza da Qt: come buttare la cartella lo decide chi chiama (nell'app, il Cestino).
L'ordine protegge i dati: prima tutti i clip sono al sicuro altrove, solo dopo si tocca l'originale.
"""

from __future__ import annotations

import os
import re
import shutil
from collections.abc import Callable, Iterable
from pathlib import Path

from kinemetra.catalog.entry import LiftEntry
from kinemetra.catalog.store import Catalog
from kinemetra.ingest.convert import WORKING_SUFFIX, default_output, is_working


def is_main_video(entry: LiftEntry, video: str | Path) -> bool:
    """True se `video` e' il video dell'alzata (o la sua copia di lavoro), non un clip accanto."""
    main = entry.video_path
    allowed = {main.resolve()} if is_working(main) else {main.resolve(), default_output(main).resolve()}
    return Path(video).resolve() in allowed


def other_clips(entry: LiftEntry, video: str | Path, skip: Iterable[Path] = ()) -> list[Path]:
    """I clip `_tNN` di `video` gia' nella cartella (anche di sessioni passate), tranne quelli in `skip`."""
    name = Path(video).name
    base = name[: -len(WORKING_SUFFIX)] if is_working(name) else Path(name).stem
    pattern = re.compile(re.escape(base) + r"_t\d{2,}" + re.escape(WORKING_SUFFIX))
    skipped = {Path(p).resolve() for p in skip}
    return sorted(p for p in entry.folder.iterdir()
                  if pattern.fullmatch(p.name) and p.resolve() not in skipped)


def keep_only(catalog: Catalog, entry: LiftEntry, clips: list[Path],
              trash: Callable[[Path], bool]) -> tuple[list[LiftEntry], bool]:
    """Sposta i `clips` (con i loro file di analisi) in nuove alzate con gli stessi dati, poi butta
    la cartella di `entry`. Restituisce le nuove alzate e se la cartella e' stata buttata davvero.

    Se uno spostamento fallisce si rimette tutto com'era e l'originale non si tocca.
    """
    folder = entry.folder.resolve()
    if catalog.root.resolve() not in folder.parents:
        raise ValueError("L'alzata è fuori dal catalogo: non la tocco.")
    if not clips:
        raise ValueError("Non c'è nessun taglio da tenere.")
    for clip in clips:
        if not clip.is_file() or clip.resolve().parent != folder or is_main_video(entry, clip):
            raise ValueError(f"Clip non valido, non elimino niente: {clip.name}")

    made: list[LiftEntry] = []
    moved: list[tuple[Path, Path]] = []
    try:
        for clip in clips:
            prefix = clip.name[: -len(".mp4")] + "."
            sidecars = [p for p in clip.parent.iterdir() if p.name.startswith(prefix) and p != clip]
            new = catalog.add(clip, entry.athlete, entry.day, entry.lift, entry.load_kg, move=True)
            made.append(new)
            moved.append((clip, new.video_path))
            for side in sidecars:
                os.replace(side, new.folder / side.name)
                moved.append((side, new.folder / side.name))
    except BaseException:
        for old, now in reversed(moved):
            os.replace(now, old)
        for new in made:
            shutil.rmtree(new.folder, ignore_errors=True)
        raise
    return made, bool(trash(entry.folder))
