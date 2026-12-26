"""Striscia di avanzamento (Apri · Analisi · Correggi · Esporta) e passo suggerito."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

STEPS = ("Apri", "Analisi", "Correggi", "Esporta")
MARK = {"todo": "○", "done": "●", "review": "◐"}


def states(has_video: bool, analysed: bool, confirmed: int, pending: int) -> dict[str, str]:
    """Stato di ogni passo: todo, done o review (da rivedere)."""
    if not has_video:
        return {s: "todo" for s in STEPS}
    corr = "review" if pending else ("done" if confirmed else "todo")
    return {"Apri": "done", "Analisi": "done" if analysed else "todo",
            "Correggi": corr if analysed else "todo", "Esporta": "todo"}


def suggestion(has_video: bool, analysed: bool, pending: int) -> tuple[str, str] | None:
    """(testo, chiave) dell'azione consigliata ora, o None se non c'è un video."""
    if not has_video:
        return None
    if not analysed:
        return "Analizza  [Ctrl+R]", "analyze"
    if pending:
        return f"Correggi ({pending} da confermare)", "confirm"
    return "Esporta video…  [Ctrl+Maiusc+V]", "export"


class ProgressStrip(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        self._labels = {s: QLabel(s) for s in STEPS}
        for lb in self._labels.values():
            lb.setObjectName("Muted")
            lay.addWidget(lb)
        self.set_states(states(False, False, 0, 0))

    def set_states(self, st: dict[str, str]) -> None:
        for s, lb in self._labels.items():
            lb.setText(f"{MARK[st[s]]} {s}")
            lb.setProperty("step", st[s])
            lb.style().unpolish(lb)
            lb.style().polish(lb)
            lb.setToolTip({"todo": "da fare", "done": "fatto", "review": "da rivedere"}[st[s]])
