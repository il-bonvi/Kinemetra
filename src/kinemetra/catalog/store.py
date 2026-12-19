"""Catalogo delle alzate: cartella radice `Atleta/AAAA-MM-GG/alzata[_carico]kg[_n]/` con `lift.json`.

La fonte di verità sono le cartelle: niente indice da tenere aggiornato. Gli atleti sono le cartelle
della radice (anche vuote, create a mano); l'elenco dei tipi di alzata sta in `catalogo.json`
nella radice (più quelli usati). Video, cache, correzioni e stile di un'alzata stanno nella sua cartella.
Atleta, alzata o data non noti: «Uncategorized» / «Senza data». La scansione trova `lift.json` a
qualunque profondità: una cartella spostata a mano non sparisce (se non è al suo posto si segnala,
senza spostarla da sé). Nessun tipo di alzata è predefinito: sono quelli creati o usati.
"""

from __future__ import annotations

import json
import os
import shutil
from datetime import date
from pathlib import Path

from kinemetra.catalog import placement
from kinemetra.catalog.entry import (FILE_NAME, LEGACY_UNCATEGORIZED, UNCATEGORIZED, LiftEntry, clean_name,
                                     is_uncategorized, read_entry, write_entry)

CONFIG = "catalogo.json"
_KEEP = object()


class Catalog:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.problems: list[str] = []          # cartelle con `lift.json` illeggibile (dall'ultima lettura)
        self.bad_folders: list[tuple[Path, str]] = []    # le stesse, con cartella e motivo (per «Mostra»)

    # --- lettura -----------------------------------------------------------------------
    def entries(self, *, athlete: str | None = None, lift: str | None = None,
                since: date | None = None, until: date | None = None) -> list[LiftEntry]:
        """Alzate (per atleta, poi data recente prima), con filtri facoltativi."""
        self.problems, self.bad_folders = [], []
        found = []
        for folder in self._scan():
            try:
                found.append(read_entry(folder))
            except ValueError as exc:
                self.problems.append(str(exc))
                self.bad_folders.append((folder, str(exc)))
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
        """Tipi di alzata: quelli creati più quelli usati (nessuno è predefinito)."""
        names = {*self._config_lifts(), *(e.lift for e in self.entries())}
        return sorted(_dedupe(names), key=str.casefold)

    def entry_of(self, path: str | Path) -> LiftEntry | None:
        """La voce del catalogo a cui appartiene `path` (un file dentro la cartella di un'alzata), o None."""
        try:
            root = self.root.resolve()
            folder = Path(path).resolve().parent
            folder.relative_to(root)
        except (ValueError, OSError):
            return None
        while folder != root:
            if (folder / FILE_NAME).is_file():
                try:
                    return read_entry(self.root / folder.relative_to(root))
                except ValueError:
                    return None
            folder = folder.parent
        return None

    def is_misplaced(self, entry: LiftEntry) -> bool:
        """True se la cartella non sta dove dicono i dati di `lift.json` («Posizione diversa dai dati»)."""
        return placement.is_misplaced(self.root, entry)

    def legacy_found(self) -> bool:
        """True se esistono ancora atleti o alzate con la vecchia dicitura «Senza categoria»."""
        return any(a.casefold() == LEGACY_UNCATEGORIZED.casefold() for a in self.athletes()) or \
            any(e.lift.casefold() == LEGACY_UNCATEGORIZED.casefold() for e in self.entries())

    # --- alzate ------------------------------------------------------------------------
    def add(self, source: str | Path, athlete: str | None = None, day: date | None = None,
            lift: str | None = None, load_kg: float | None = None, *, move: bool = False) -> LiftEntry:
        """Mette il video nel catalogo (lo copia; con `move` lo sposta) e crea la scheda dell'alzata."""
        src = Path(source)
        if not src.is_file():
            raise FileNotFoundError(f"Video non trovato: {src}")
        _check_load(load_kg)
        entry = LiftEntry(self._athlete_name(athlete or UNCATEGORIZED), day, _lift_name(lift or UNCATEGORIZED),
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
            lift=entry.lift if lift is None else _lift_name(lift),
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

    def remove(self, entry: LiftEntry) -> None:
        """Elimina l'alzata con tutti i suoi file (video, analisi, correzioni). Solo dentro la radice."""
        folder, root = entry.folder.resolve(), self.root.resolve()
        if folder == root or root not in folder.parents:
            raise ValueError("L'alzata è fuori dal catalogo: non la tocco.")
        shutil.rmtree(folder)
        self._prune(entry.folder.parent)

    def reorder(self, entry: LiftEntry) -> LiftEntry:
        """«Riordina», prima scelta: sposta la cartella dove i dati di `lift.json` dicono che deve stare."""
        target = self._free_folder(entry)
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(entry.folder, target)
        self._prune(entry.folder.parent)
        return entry.with_changes(folder=target)

    def adopt_path(self, entry: LiftEntry) -> LiftEntry:
        """«Riordina», seconda scelta: aggiorna `lift.json` con quello che dice il percorso (ValueError se
        il percorso non è del tipo `Atleta/data/alzata`)."""
        d = placement.data_from_path(self.root, entry.folder)
        if d is None:
            raise ValueError("Il percorso non è del tipo Atleta/data/alzata: usa «Sposta la cartella».")
        new = entry.with_changes(athlete=self._athlete_name(d["athlete"]), day=d["day"],
                                 lift=_lift_name(d["lift"]), load_kg=d["load_kg"])
        write_entry(new)
        return new

    def merge_legacy(self) -> int:
        """Unisce «Senza categoria» in «Uncategorized» (atleta e alzata). Restituisce quante alzate cambiano."""
        n = 0
        for e in self.entries():
            if e.athlete.casefold() == LEGACY_UNCATEGORIZED.casefold() or e.lift.casefold() == LEGACY_UNCATEGORIZED.casefold():
                self.update(e, athlete=UNCATEGORIZED if e.athlete.casefold() == LEGACY_UNCATEGORIZED.casefold() else None,
                            lift=UNCATEGORIZED if e.lift.casefold() == LEGACY_UNCATEGORIZED.casefold() else None)
                n += 1
        for a in self.athletes():
            if a.casefold() == LEGACY_UNCATEGORIZED.casefold():
                try:
                    self.remove_athlete(a)
                except ValueError:
                    pass
        return n

    # --- atleti ------------------------------------------------------------------------
    def add_athlete(self, name: str) -> str:
        """Crea un atleta (cartella vuota). Se esiste già (maiuscole a parte) restituisce quello."""
        name = self._athlete_name(name)
        (self.root / name).mkdir(parents=True, exist_ok=True)
        return name

    def rename_athlete(self, old: str, new: str) -> str:
        """Rinomina un atleta; se `new` esiste già, le alzate vengono unite a quello."""
        if old.casefold() == UNCATEGORIZED.casefold():
            raise ValueError(f"«{UNCATEGORIZED}» non si rinomina: si svuota smistando i video.")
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
        for folder in self._scan(dst):
            try:
                write_entry(read_entry(folder).with_changes(athlete=new_name))
            except ValueError:
                pass                                      # scheda illeggibile: resta segnalata
        return new_name

    def remove_athlete(self, name: str) -> None:
        """Toglie un atleta senza alzate (ValueError se ne ha o se la cartella contiene altro)."""
        if name.casefold() == UNCATEGORIZED.casefold():
            raise ValueError(f"«{UNCATEGORIZED}» non si elimina: si svuota smistando i video.")
        if self.entries(athlete=name):
            raise ValueError(f"{name} ha dei video: spostali o unisci l'atleta a un altro.")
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
            raise ValueError(f"«{name}» è usato da dei video: cambiali o unisci il tipo a un altro.")
        self._save_lifts([k for k in self._config_lifts() if k.casefold() != name.casefold()])

    # --- interno -----------------------------------------------------------------------
    def _config_lifts(self) -> list[str]:
        try:
            d = json.loads((self.root / CONFIG).read_text(encoding="utf-8"))
            return [clean_name(str(x)) for x in d.get("lifts", [])]
        except (OSError, ValueError, TypeError):
            return []

    def _save_lifts(self, lifts: list[str]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / CONFIG).write_text(json.dumps({"format_version": 1, "lifts": _dedupe(lifts)},
                                                   ensure_ascii=False, indent=1), encoding="utf-8")

    def _scan(self, base: Path | None = None):
        """Le cartelle con `lift.json`, a qualunque profondità (cartelle `.x` e `_x` escluse)."""
        base = base or self.root
        if not base.is_dir():
            return
        for dirpath, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d[0] not in "._")
            if FILE_NAME in files and Path(dirpath) != self.root:
                dirs[:] = []
                yield Path(dirpath)

    def _athlete_name(self, name: str) -> str:
        """Se esiste già un atleta con lo stesso nome (maiuscole a parte) usa quello scritto prima.
        «Senza categoria» (vecchia dicitura) vale «Uncategorized»."""
        name = UNCATEGORIZED if is_uncategorized(clean_name(name)) else clean_name(name)
        for existing in self.athletes():
            if existing.casefold() == name.casefold():
                return existing
        return name

    def _free_folder(self, e: LiftEntry) -> Path:
        base = placement.folder_base(e)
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


def _lift_name(name: str) -> str:
    name = clean_name(name)
    return UNCATEGORIZED if is_uncategorized(name) else name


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
