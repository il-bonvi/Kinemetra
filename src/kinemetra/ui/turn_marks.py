"""Inversioni dell'anca da mostrare: numerate sul video (rep corrente) e sul grafico (tutte)."""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from kinemetra.pose.skeleton import INDEX
from kinemetra.turns import joint_turns
from kinemetra.ui.trail_paint import trail_span

COLOR = QColor("#ffe63c")
GRAB = 12           # pixel entro cui il clic prende il punto


class TurnMarks:
    def __init__(self, view, graph) -> None:
        self.view, self.graph = view, graph
        self._key = None
        self._turns: list = []

    def update(self, analysis, spans, index: int, on: bool) -> None:
        if analysis is None or not on:
            self._key, self._turns = None, []
            self.view.set_turns([])
            self.graph.set_turns([])
            return
        key = (id(analysis), tuple(spans))
        if key != self._key:
            proc = analysis.proc
            self._key = key
            self._turns = joint_turns(proc.points, proc.unreliable, proc.side, spans)
            self.graph.set_turns([(t.frame, label(t)) for t in self._turns])
        span = trail_span(spans, index, analysis.n_frames)
        i = INDEX[f"{analysis.proc.side[0]}_hip"]
        self.view.set_turns([] if span is None else [
            (*analysis.proc.points[t.frame, i, :2], label(t), t.frame)
            for t in self._turns if span[0] <= t.frame <= span[1]])


def label(turn) -> str:
    return f"{turn.number}{'▲' if turn.top else '▼'}"


def paint_turns(p: QPainter, to_widget, turns) -> None:
    """Rombi con il numero; pari a sinistra e dispari a destra, così i vicini non si coprono."""
    for n, (x, y, text, _frame) in enumerate(turns):
        q = to_widget(x, y)
        if not (q.x() == q.x() and q.y() == q.y()):      # punto mancante
            continue
        p.setPen(QPen(QColor(0, 0, 0, 200), 1.5))
        p.setBrush(COLOR)
        p.drawPolygon([q + QPointF(0, -6), q + QPointF(6, 0), q + QPointF(0, 6), q + QPointF(-6, 0)])
        w = p.fontMetrics().horizontalAdvance(text) + 8
        left = q.x() + 10 if n % 2 == 0 else q.x() - 10 - w
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 170))
        p.drawRoundedRect(int(left), int(q.y()) - 9, w, 18, 4, 4)
        p.setPen(COLOR)
        p.drawText(int(left) + 4, int(q.y()) + 5, text)
    p.setBrush(Qt.BrushStyle.NoBrush)


def turn_at(turns, to_widget, pos: QPointF) -> int | None:
    """Frame del punto sotto il clic, o None."""
    near = [((to_widget(x, y) - pos).manhattanLength(), frame) for x, y, _t, frame in turns]
    best = min(near, default=None)
    return best[1] if best and best[0] <= GRAB else None
