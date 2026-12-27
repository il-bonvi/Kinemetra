"""Metriche del Confronto (A, B, differenza) ed esportazione CSV."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHeaderView, QVBoxLayout, QWidget

from kinemetra.compare import Aligned, Lift, compare_metrics, write_comparison_csv
from kinemetra.ui.compare_table import CompareTable
from kinemetra.ui.kit import Button

ROW = 21                # altezza di una riga della tabella


def metric_rows(a: Lift, b: Lift, angles: list[str]) -> list[tuple[str, float | None, float | None]]:
    """Durata e metriche degli angoli scelti (tutti se non ne e' scelto nessuno)."""
    rows = sorted(compare_metrics(a, b), key=lambda r: not r[0].startswith(("Durata", "Fase")))
    if not angles:
        return rows
    return [r for r in rows if r[0].startswith(("Durata", "Fase")) or r[0].split(" ")[0] in angles]


def export_comparison(al: Aligned, a: tuple[Path, int | None], b: tuple[Path, int | None]) -> Path:
    """CSV accanto al video di A; il nome dice quali video e quali rep. `a`, `b`: (video, rep da 0)."""
    def name(video: Path, rep: int | None) -> str:
        return video.stem.removesuffix(".kinemetra") + ("" if rep is None else f"-rep{rep + 1}")

    other = name(*b) if a[0].parent == b[0].parent else f"{b[0].parent.parent.name}-{name(*b)}"
    return write_comparison_csv(a[0].with_name(f"{name(*a)}_vs_{other}.compare.csv"), al, "A", "B")


class DuelMetrics(QWidget):
    export_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.table = CompareTable()
        self.table.set_labels("A", "B")
        self.table.verticalHeader().setDefaultSectionSize(ROW)       # piu' righe in poco spazio
        self.table.verticalHeader().setMinimumSectionSize(ROW)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.csv = Button("Esporta CSV", "secondary", tip="Le curve di tutti gli angoli, accanto al video di A")
        self.csv.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.csv.clicked.connect(lambda _c=False: self.export_requested.emit())
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.table, 1)           # il pulsante CSV sta nella riga sopra i grafici
        self.setMinimumWidth(360)
        self.setMaximumWidth(460)

    def set_lifts(self, a: Lift, b: Lift, angles: list[str]) -> None:
        self.table.set_rows(metric_rows(a, b, angles))

    def table_height(self) -> int:
        """Altezza che mostra tutte le righe senza scorrere."""
        head = self.table.horizontalHeader().sizeHint().height()
        return head + self.table.verticalHeader().length() + 2 * self.table.frameWidth()
