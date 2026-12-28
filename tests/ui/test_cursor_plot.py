import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("pyqtgraph")

from PySide6.QtWidgets import QApplication

from kinemetra.ui.graph import AngleGraph


def _settle():
    for _ in range(10):
        QApplication.processEvents()


def test_muovere_il_cursore_non_ridisegna_le_curve():
    QApplication.instance() or QApplication([])
    graph = AngleGraph()
    graph.resize(800, 220)
    values = 90 + 40 * np.sin(np.linspace(0, 20, 600))
    graph.set_data({"knee": values}, {"knee": np.zeros(600, bool)}, 30.0, {"knee"})
    graph.show()
    _settle()
    graph.grab()
    before = graph.renders
    for frame in range(0, 600, 30):
        graph.set_position(frame)
        graph.viewport().repaint()
    assert graph.renders == before
    assert len(graph.cursor_lines()) == 1
    graph.set_data({"knee": values + 10}, {"knee": np.zeros(600, bool)}, 30.0, {"knee"})
    _settle()
    graph.grab()
    assert graph.renders > before                    # dati nuovi: curve ridisegnate
