"""Editor: barra in alto, rail di strumenti a sinistra, video al centro, pannello dello strumento a destra
(chiuso finché non serve) e, sotto il video, grafici e banda unica timeline + trasporto."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QSplitter, QVBoxLayout, QWidget

from kinemetra.ui.editor_top import TopBar
from kinemetra.ui.side_panel import SidePanel
from kinemetra.ui.tool_rail import ToolRail


class EditorView(QWidget):
    def __init__(self, view, graph, bar_graph, timeline, transport,
                 tools: list[tuple[str, str, str, QWidget, QWidget]], rep_bar=None, parent=None,
                 cut_bar=None) -> None:
        """`tools`: (nome dell'icona, nome, scorciatoia, pannello, contenitore da mostrare) per ciascuno strumento."""
        super().__init__(parent)
        self.panels = [t[3] for t in tools]
        self.topbar = TopBar()
        self.rail = ToolRail([(g, n, k) for g, n, k, _p, _c in tools])
        band = QFrame()
        band.setObjectName("Band")
        bl = QVBoxLayout(band)
        bl.setContentsMargins(8, 6, 8, 6)
        bl.setSpacing(4)
        self._normal, self._cut_bar = QWidget(), cut_bar      # in modalita' taglio si scambiano
        nl = QVBoxLayout(self._normal)
        nl.setContentsMargins(0, 0, 0, 0)
        nl.setSpacing(4)
        if rep_bar is not None:
            nl.addWidget(rep_bar)
        nl.addWidget(timeline)
        bl.addWidget(self._normal)
        if cut_bar is not None:
            cut_bar.hide()
            bl.addWidget(cut_bar)
        bl.addWidget(transport)
        center = QWidget()
        cl = QVBoxLayout(center)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        cl.addWidget(view, 3)
        cl.addWidget(graph, 1)
        cl.addWidget(bar_graph, 1)
        cl.addWidget(band)
        self._center, self._bar_graph = cl, bar_graph
        self.split = QSplitter(Qt.Orientation.Horizontal)
        self.split.setChildrenCollapsible(False)
        self.split.addWidget(center)
        self.side = SidePanel(self.split)
        for _g, name, _k, panel, container in tools:
            self.side.add(container, name, panel)
        self.split.addWidget(self.side)
        self.split.setStretchFactor(0, 1)
        self.split.setStretchFactor(1, 0)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self.rail)
        body.addWidget(self.split, 1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.topbar)
        lay.addLayout(body, 1)
        self.rail.picked.connect(lambda i: self.side.open(i) if i >= 0 else self.side.close())
        self.side.currentChanged.connect(self.rail.set_current)

    def set_cutting(self, on: bool) -> None:
        """Barra di taglio al posto di rep e timeline."""
        if self._cut_bar is not None:
            self._normal.setVisible(not on)
            self._cut_bar.setVisible(on)

    def dock_bar_graph(self, section, below: bool) -> None:
        """Grafico del bilanciere sotto il video oppure nella `section` del pannello."""
        graph = self._bar_graph
        if below:
            self._center.insertWidget(self._center.count() - 1, graph, 1)
            graph.setMinimumHeight(230)
        else:
            section.add(graph)
            graph.setMinimumHeight(280)

    def show_tool(self, i: int) -> None:
        self.side.open(i)

    def toggle_tool(self, i: int) -> None:
        (self.side.close if self.side.index() == i else lambda: self.side.open(i))()

    def current_panel(self) -> QWidget | None:
        i = self.side.index()
        return self.panels[i] if i >= 0 else None
