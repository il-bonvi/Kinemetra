"""Catalogo delle alzate: cartella radice `Atleta/AAAA-MM-GG/alzata[_carico]kg[_n]/` con `lift.json`.

La fonte di verità sono le cartelle: niente indice da tenere aggiornato. Gli atleti sono le cartelle
della radice (anche vuote, create a mano); l'elenco dei tipi di alzata sta in `catalogo.json`
nella radice (più quelli usati). Video, cache, correzioni e stile di un'alzata stanno nella sua cartella.
Atleta, alzata o data non noti: «Senza categoria» / «Senza data».
"""

from __future__ import annotations

import json
import os
import shutil
from datetime import date
from pathlib import Path

from kinemetra.catalog.entry import (FILE_NAME, NO_DATE, UNCATEGORIZED, LiftEntry, clean_name, load_text,
                                     read_entry, write_entry)

CONFIG = "catalogo.json"
DEFAULT_LIFTS = ["squat", "stacco", "slancio", "strappo", "power clean", "affondo"]
_KEEP = object()


class Catalog:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.problems: list[str] = []          # cartelle con `lift.json` illeggibile (dall'ultima lettura)

    # --- lettura -----------------------------------------------------------------------
    def entries(self, *, athlete: str | None = None, lift: str | None = None,
                since: date | None = None, until: date | None = None) -> list[LiftEntry]:
        """Alzate (per atleta, poi data recente prima), con filtri facoltativi."""
        self.problems = []
        found = []
        for f in sorted(self.root.glob(f"*/*/*/{FILE_NAME}")):
            try:
                found.append(read_entry(f.parent))
            except ValueError as exc:
                self.problems.append(str(exc))
        keep = [e for e in found
                if (athlete is None or e.athlete.casefold() == athlete.casefold())
                and (lift is None or e.lift.casefold() == lift.casefold())
                and (since is None or (e.day is not None and e.day >= since))
                and (until is None or (e.day is not None and e.day <= until))]
        return sorted(keep, key=lambda e: (e.athlete.casefold(), -(e.day.toordinal() if e.day else 0),
                                           e.lift.casefold(), e.folder.name))

    def athletes(self) -> list[str]:
        """Le cartelle della radice (anche senza alzate) e gli atleti delle schede."""
        names = {d.name for d in self.root.iterdir() if d.is_dir() and d.name[0] not in "._"} if self.root.is_dir() else set()
        names |= {e.athlete for e in self.entries()}
        return sorted(names, key=str.casefold)

    def lifts(self) -> list[str]:
        """Tipi di alzata: quelli creati (o predefiniti) più quelli usati."""
        names = {*self._config_lifts(), *(e.lift for e in self.entries())}
        return sorted(_dedupe(names), key=str.casefold)

    def entry_of(self, path: str | Path) -> LiftEntry | None:
        """La voce del catalogo a cui appartiene `path` (un file dentro la cartella di un'alzata), o None."""
        try:
            rel = Path(path).resolve().relative_to(self.root.resolve())
        except (ValueError, OSError):
            return None
        if len(rel.parts) < 4:
            return None
        folder = self.root / Path(*rel.parts[:3])
        try:
            return read_entry(folder)
        except ValueError:
            return None

    # --- alzate ------------------------------------------------------------------------
    def add(self, source: str | Path, athlete: str | None = None, day: date | None = None,
            lift: str | None = None, load_kg: float | None = None, *, move: bool = False) -> LiftEntry:
        """Mette il video nel catalogo (lo copia; con `move` lo sposta) e crea la scheda dell'alzata."""
        src = Path(source)
        if not src.is_file():
            raise FileNotFoundError(f"Video non trovato: {src}")
        _check_load(load_kg)
        entry = LiftEntry(self._athlete_name(athlete or UNCATEGORIZED), day, clean_name(lift or UNCATEGORIZED),
                          load_kg, src.name)
        folder = self._free_folder(entry)
        folder.mkdir(parents=True)
        entry = entry.with_changes(folder=folder)
        (shutil.move if move else shutil.copy2)(src, entry.video_path)
        write_entry(entry)
        return entry

    def update(self, entry: LiftEntry, *, athlete: str | None = None, day=_KEEP, lift: str | None = None,
               load_kg=_KEEP) -> LiftEntry:
        """Cambia i dati dell'alzata e sposta la cartella di conseguenza (se il posto è occupato
        aggiunge `_2`, mai sovrascritture). `day` e `load_kg` accettano None = non indicato."""
        new = entry.with_changes(
            athlete=entry.athlete if athlete is None else self._athlete_name(athlete),
            day=entry.day if day is _KEEP else day,
            lift=entry.lift if lift is None else clean_name(lift),
            load_kg=entry.load_kg if load_kg is _KEEP else load_kg)
        _check_load(new.load_kg)
        if new == entry:
            return entry
        if (new.athlete, new.day, new.lift, new.load_kg) != (entry.athlete, entry.day, entry.lift, entry.load_kg):
            target = self._free_folder(new)
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(entry.folder, target)
            new = new.with_changes(folder=target)
            self._prune(entry.folder.parent)
        write_entry(new)
        return new

    # --- atleti ------------------------------------------------------------------------
    def add_athlete(self, name: str) -> str:
        """Crea un atleta (cartella vuota). Se esiste già (maiuscole a parte) restituisce quello."""
        name = self._athlete_name(name)
        (self.root / name).mkdir(parents=True, exist_ok=True)
        return name

    def rename_athlete(self, old: str, new: str) -> str:
        """Rinomina un atleta; se `new` esiste già, le alzate vengono unite a quello."""
        new_name = self._athlete_name(new)
        if new_name == old:
            return old
        src, dst = self.root / old, self.root / new_name
        if dst.exists() and new_name.casefold() != old.casefold():
            for e in self.entries(athlete=old):
                self.update(e, athlete=new_name)
            try:
                self.remove_athlete(old)
            except ValueError:
                pass                                  # resta qualcosa dentro: la cartella non si tocca
            return new_name
        tmp = self.root / f".rinomina_{old}"
        os.replace(src, tmp)
        os.replace(tmp, dst)
        for f in dst.glob(f"*/*/{FILE_NAME}"):
            try:
                write_entry(read_entry(f.parent).with_changes(athlete=new_name))
            except ValueError:
                pass                                      # scheda illeggibile: resta segnalata
        return new_name

    def remove_athlete(self, name: str) -> None:
        """Toglie un atleta senza alzate (ValueError se ne ha o se la cartella contiene altro)."""
        if self.entries(athlete=name):
            raise ValueError(f"{name} ha delle alzate: spostale o modificale prima.")
        folder = self.root / name
        for d in sorted((p for p in folder.rglob("*") if p.is_dir()), reverse=True):
            if not any(d.iterdir()):
                d.rmdir()
        try:
            folder.rmdir()
        except OSError as exc:
            raise ValueError(f"La cartella di {name} contiene altri file: {folder}") from exc

    # --- tipi di alzata ----------------------------------------------------------------
    def add_lift_type(self, name: str) -> str:
        name = clean_name(name)
        known = self.lifts()
        for k in known:
            if k.casefold() == name.casefold():
                return k
        self._save_lifts([*self._config_lifts(), name])
        return name

    def rename_lift_type(self, old: str, new: str) -> str:
        """Rinomina un tipo di alzata anche nelle alzate che lo usano."""
        new = clean_name(new)
        if new == old:
            return old
        self._save_lifts([new if k == old else k for k in self._config_lifts()] + ([new] if old not in self._config_lifts() else []))
        for e in self.entries(lift=old):
            self.update(e, lift=new)
        return new

    def remove_lift_type(self, name: str) -> None:
        if self.entries(lift=name):
            raise ValueError(f"«{name}» è usato da alcune alzate: cambiale prima.")
        self._save_lifts([k for k in self._config_lifts() if k.casefold() != name.casefold()])

    # --- interno -----------------------------------------------------------------------
    def _config_lifts(self) -> list[str]:
        try:
            d = json.loads((self.root / CONFIG).read_text(encoding="utf-8"))
            return [clean_name(str(x)) for x in d.get("lifts", [])]
        except (OSError, ValueError, TypeError):
            return list(DEFAULT_LIFTS)

    def _save_lifts(self, lifts: list[str]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / CONFIG).write_text(json.dumps({"format_version": 1, "lifts": _dedupe(lifts)},
                                                   ensure_ascii=False, indent=1), encoding="utf-8")

    def _athlete_name(self, name: str) -> str:
        """Se esiste già un atleta con lo stesso nome (maiuscole a parte) usa quello scritto prima."""
        name = clean_name(name)
        for existing in self.athletes():
            if existing.casefold() == name.casefold():
                return existing
        return name

    def _free_folder(self, e: LiftEntry) -> Path:
        base = e.lift + (f"_{load_text(e.load_kg)}kg" if e.load_kg is not None else "")
        parent = self.root / e.athlete / e.day_text
        folder, n = parent / base, 1
        while folder.exists():
            n += 1
            folder = parent / f"{base}_{n}"
        return folder

    def _prune(self, folder: Path) -> None:
        """Toglie la cartella della data rimasta vuota. Quella dell'atleta resta (l'atleta esiste ancora)."""
        if folder != self.root and folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def _check_load(load_kg: float | None) -> None:
    if load_kg is not None and load_kg < 0:
        raise ValueError("Il carico non può essere negativo.")


def _dedupe(names) -> list[str]:
    seen, out = set(), []
    for n in names:
        if n.casefold() not in seen:
            seen.add(n.casefold())
            out.append(n)
    return out
