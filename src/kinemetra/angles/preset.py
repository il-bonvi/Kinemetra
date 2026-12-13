"""Preset degli esercizi (YAML): quali angoli calcolare, su quale lato."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources
from pathlib import Path

import yaml

from kinemetra.angles.geometry import CLINICAL
from kinemetra.pose.skeleton import INDEX

SIDES = ("auto", "left", "right", "both")
REFS = ("vertical", "horizontal")
_SIDED = {"shoulder", "elbow", "wrist", "hip", "knee", "ankle", "heel", "toe"}
_SHARED = {"nose", "hip_center", "neck"}


@dataclass(frozen=True)
class AngleDef:
    id: str
    type: str  # "joint" | "lines" | "segment"
    points: tuple[str, ...]
    clinical: str = "flexion"  # solo per joint
    ref: str = ""  # solo per segment: "vertical" | "horizontal"


@dataclass(frozen=True)
class Preset:
    name: str
    view: str
    side: str
    angles: tuple[AngleDef, ...]


def _check_point(name: str, where: str) -> None:
    if name not in _SIDED and name not in _SHARED:
        raise ValueError(f"{where}: punto sconosciuto '{name}'")


def parse_preset(data: dict, source: str = "preset") -> Preset:
    try:
        name, side = str(data["name"]), str(data.get("side", "auto"))
        raw_angles = data["angles"]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"{source}: mancano i campi 'name' o 'angles'") from exc
    if side not in SIDES:
        raise ValueError(f"{source}: side '{side}' non valido (usa {', '.join(SIDES)})")
    angles = []
    for a in raw_angles:
        where = f"{source}/{a.get('id', '?')}"
        pts = tuple(a.get("points", ()))
        kind = a.get("type")
        if kind == "joint":
            if len(pts) != 3:
                raise ValueError(f"{where}: un giunto richiede 3 punti")
            clinical = a.get("clinical", "flexion")
            if clinical not in CLINICAL:
                raise ValueError(f"{where}: clinical '{clinical}' non valido")
            d = AngleDef(a["id"], kind, pts, clinical=clinical)
        elif kind == "lines":
            if len(pts) != 4:
                raise ValueError(f"{where}: 'lines' richiede 4 punti (p0->p1 e p2->p3)")
            clinical = a.get("clinical", "dorsiflexion")
            if clinical not in CLINICAL:
                raise ValueError(f"{where}: clinical '{clinical}' non valido")
            d = AngleDef(a["id"], kind, pts, clinical=clinical)
        elif kind == "segment":
            if len(pts) != 2:
                raise ValueError(f"{where}: un segmento richiede 2 punti")
            if a.get("ref") not in REFS:
                raise ValueError(f"{where}: ref deve essere vertical o horizontal")
            d = AngleDef(a["id"], kind, pts, ref=a["ref"])
        else:
            raise ValueError(f"{where}: type deve essere joint, lines o segment")
        for p in pts:
            _check_point(p, where)
        angles.append(d)
    ids = [a.id for a in angles]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{source}: id duplicati")
    return Preset(name, str(data.get("view", "lateral")), side, tuple(angles))


def load_preset(name_or_path: str) -> Preset:
    """Carica un preset per nome (cartella `presets/` del pacchetto) o da percorso .yaml."""
    p = Path(name_or_path)
    if p.suffix in (".yaml", ".yml") and p.is_file():
        text, source = p.read_text(encoding="utf-8"), str(p)
    else:
        res = resources.files("kinemetra.presets") / f"{name_or_path}.yaml"
        if not res.is_file():
            raise ValueError(f"Preset '{name_or_path}' non trovato. Disponibili: "
                             f"{', '.join(list_presets())}")
        text, source = res.read_text(encoding="utf-8"), name_or_path
    return parse_preset(yaml.safe_load(text), source)


def list_presets() -> list[str]:
    return sorted(r.name[:-5] for r in resources.files("kinemetra.presets").iterdir()
                  if r.name.endswith(".yaml"))


def resolve_point(name: str, side: str) -> int:
    """Indice dello scheletro: 'knee' + 'left' -> l_knee; 'nose' resta 'nose'."""
    full = name if name in _SHARED else f"{'l' if side == 'left' else 'r'}_{name}"
    return INDEX[full]
