"""Segmenti e punti mostrati nel Confronto: gli stessi del video normale, nel suo `x.look.json`."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from kinemetra.ui.appearance_link import look_path
from kinemetra.ui.overlay_style import OverlayStyle

SHARED = ("parts", "hidden_bones", "hidden_points")      # solo questi campi vengono riscritti


class LookStore:
    """Aspetto per video di lavoro (A e B con lo stesso video lo condividono)."""

    def __init__(self, default: Callable[[], OverlayStyle]) -> None:
        self.default = default              # aspetto attuale dell'editor, per i video mai ritoccati
        self._cache: dict[Path, OverlayStyle] = {}

    def forget(self) -> None:
        """I file possono essere cambiati nell'editor: si rileggono."""
        self._cache.clear()

    def style(self, video: Path) -> OverlayStyle:
        video = Path(video)
        if video not in self._cache:
            try:
                st = OverlayStyle.from_dict(json.loads(look_path(video).read_text(encoding="utf-8")))
            except Exception:               # manca o e' rovinato: vale l'aspetto attuale
                st = replace(self.default(), far_ranges=())
            self._cache[video] = st
        return self._cache[video]

    def set_part(self, video: Path, part: str, on: bool) -> None:
        parts = self.style(video).parts
        self._save(video, parts=parts | {part} if on else parts - {part})

    def hide(self, video: Path, kind: str, key: str) -> None:
        field = "hidden_bones" if kind == "bone" else "hidden_points"
        self._save(video, **{field: tuple(sorted({*getattr(self.style(video), field), key}))})

    def show(self, video: Path, kind: str, key: str) -> None:
        field = "hidden_bones" if kind == "bone" else "hidden_points"
        self._save(video, **{field: tuple(k for k in getattr(self.style(video), field) if k != key)})

    def show_all(self, video: Path) -> None:
        self._save(video, parts=OverlayStyle().parts, hidden_bones=(), hidden_points=())

    def _save(self, video: Path, **changes) -> None:
        """OSError se il file non si puo' scrivere (la scelta vale comunque fino all'uscita)."""
        video = Path(video)
        st = self._cache[video] = replace(self.style(video), **changes)
        path = look_path(video)
        full = st.to_dict()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = full
        data.update({k: full[k] for k in SHARED})       # il resto (colori, lato, curve spente) resta
        path.write_text(json.dumps(data), encoding="utf-8")
