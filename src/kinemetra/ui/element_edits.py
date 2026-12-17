"""Ritocchi a singoli punti e linee dello scheletro, fatti cliccando sul video."""

from __future__ import annotations


class ElementEdits:
    """Stato dei ritocchi (senza Qt). Il colore delle linee sta in `ColorLists.bone_over`."""

    def __init__(self) -> None:
        self.bone_width: dict[str, float] = {}
        self.bone_hidden: set[str] = set()
        self.point_color: dict[str, str] = {}
        self.point_size: dict[str, float] = {}
        self.point_hidden: set[str] = set()

    def kwargs(self) -> dict:
        """Campi di `OverlayStyle` che corrispondono ai ritocchi."""
        return dict(bone_widths=tuple(sorted(self.bone_width.items())),
                    hidden_bones=tuple(sorted(self.bone_hidden)),
                    point_colors=tuple(sorted(self.point_color.items())),
                    point_sizes=tuple(sorted(self.point_size.items())),
                    hidden_points=tuple(sorted(self.point_hidden)))

    def load(self, st) -> None:
        self.bone_width, self.bone_hidden = dict(st.bone_widths), set(st.hidden_bones)
        self.point_color, self.point_size = dict(st.point_colors), dict(st.point_sizes)
        self.point_hidden = set(st.hidden_points)

    def clear(self) -> None:
        self.load(_Empty)

    def reset(self, kind: str, key: str) -> None:
        """Toglie i ritocchi di un solo elemento (il colore delle linee lo gestisce il chiamante)."""
        if kind == "bone":
            self.bone_width.pop(key, None)
            self.bone_hidden.discard(key)
        else:
            self.point_color.pop(key, None)
            self.point_size.pop(key, None)
            self.point_hidden.discard(key)

    def count_hidden(self) -> int:
        return len(self.bone_hidden) + len(self.point_hidden)


class _Empty:
    bone_widths = hidden_bones = point_colors = point_sizes = hidden_points = ()
