"""Stili di aspetto salvati dall'utente (uno per file, nella cartella dell'utente, validi per ogni video)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path


def looks_dir() -> Path:
    """`~/.kinemetra/looks` (cambiabile con la variabile KINEMETRA_LOOKS, per i test)."""
    return Path(os.environ.get("KINEMETRA_LOOKS") or Path.home() / ".kinemetra" / "looks")


def clean_name(name: str) -> str:
    return re.sub(r"[^\w .\-]", "", name, flags=re.UNICODE).strip()[:40]


def list_looks() -> list[str]:
    d = looks_dir()
    return sorted(p.stem for p in d.glob("*.json")) if d.is_dir() else []


def save(name: str, look: dict) -> str:
    """Salva (o sostituisce) lo stile; restituisce il nome pulito."""
    name = clean_name(name)
    if not name:
        raise ValueError("Nome non valido.")
    looks_dir().mkdir(parents=True, exist_ok=True)
    (looks_dir() / f"{name}.json").write_text(json.dumps(look, indent=1), encoding="utf-8")
    return name


def load(name: str) -> dict:
    return json.loads((looks_dir() / f"{clean_name(name)}.json").read_text(encoding="utf-8"))


def delete(name: str) -> None:
    (looks_dir() / f"{clean_name(name)}.json").unlink(missing_ok=True)
