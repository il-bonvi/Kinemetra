"""Scheda Aspetto: cosa e come si disegna (scheletro, angoli). Vale in app e nel video esportato.

Ordine delle sezioni (dalla più usata alla più rara): Vista · Bilanciere · Scie · Scheletro · Lato lontano ·
Linee e punti · Colori · Angoli · Ritocchi sul video. «Esporta» sta fisso in basso.
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel,
                               QListView, QListWidget, QPushButton, QVBoxLayout, QWidget)

from kinemetra.ui.angles_box import AnglesBox
from kinemetra.ui.appearance_colors import ColorLists
from kinemetra.ui.appearance_style import read_style, write_style
from kinemetra.ui.bar_box import BarBox
from kinemetra.ui.kit import Section, set_variant
from kinemetra.ui.color_button import ColorButton
from kinemetra.ui.element_edits import ElementEdits
from kinemetra.ui.graph_legend import ChipRow
from kinemetra.ui.hidden_list import HiddenList
from kinemetra.ui.look_bar import LookBar
from kinemetra.ui.overlay_style import (CUSTOM, DEFAULT_CUSTOM, DEFAULT_PART_COLORS, FAR_LOOKS,
                                        PALETTES, PARTS, POINT_MODES, POINT_STYLES, SIDES, UNCERTAIN, OverlayStyle)
from kinemetra.ui.scroll import scrollable
from kinemetra.ui.timecode import format_time
from kinemetra.ui.trail_box import TrailBox


class AppearancePanel(QWidget):
    changed = Signal()
    export_requested = Signal()
    add_range_requested = Signal()      # aggiungi l'intervallo tra I e O
    goto_requested = Signal(int)        # vai al primo frame di un intervallo
    graph_toggled = Signal(bool)        # grafico sotto al video acceso/spento
    angle_toggled = Signal(str, bool)   # un angolo acceso/spento (curva e valore sul video)
    view_requested = Signal(str)        # vista in app: video | black | side

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.fps = 25.0
        self.ranges: list[tuple[int, int]] = []
        self.edits = ElementEdits()          # ritocchi a singoli punti e linee (clic sul video)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        self.looks = LookBar(self.style, self.set_style)
        lay.addWidget(self.looks)
        side_row = QHBoxLayout()                    # il lato è la prima scelta: vale per tutto il resto
        self.side = self._combo(SIDES)
        side_row.addWidget(QLabel("Lato"))
        side_row.addWidget(self.side, 1)
        lay.addLayout(side_row)
        self.sections = [self._shown_section(), self._view_section(), self._bar_section(), self._trail_section(), self._skeleton_section(), self._far_section(),
                         self._lines_section(), self._color_section(), self._angles_section(),
                         self._edits_section()]
        for sec in self.sections:
            lay.addWidget(sec)
        lay.addStretch(1)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scrollable(inner), 1)
        outer.addLayout(self._footer())
        self._sync()

    # --- sezioni -----------------------------------------------------------------------
    def _shown_section(self) -> Section:
        """Cosa si vede: il grafico sotto al video e quali angoli (curve e valori sul video)."""
        sec = Section("Angoli e grafico")
        self.graph_check = QCheckBox("Mostra il grafico sotto al video  [G]")
        self.graph_check.setChecked(True)
        self.graph_check.toggled.connect(self.graph_toggled)
        sec.form.addRow(self.graph_check)
        self.angle_toggles = ChipRow()
        self.angle_toggles.toggled.connect(self.angle_toggled)
        self.angle_toggles.set_empty_text("Gli angoli compaiono dopo l'analisi.")
        sec.form.addRow(QLabel("Angoli mostrati (grafico e video)"))
        sec.form.addRow(self.angle_toggles)
        return sec

    def _view_section(self) -> Section:
        sec = Section("Vista")
        self.view_combo = QComboBox()
        for text, mode in (("Video con scheletro", "video"), ("Solo scheletro", "black"),
                           ("Video e scheletro affiancati", "side")):
            self.view_combo.addItem(text, mode)
        self.view_combo.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.view_combo.activated.connect(lambda i: self.view_requested.emit(self.view_combo.itemData(i)))
        sec.form.addRow("Vista", self.view_combo)
        return sec

    def _bar_section(self) -> Section:
        sec = Section("Bilanciere")
        self.bar = BarBox()
        self.bar.changed.connect(self.changed)
        sec.add(self.bar)
        return sec

    def _trail_section(self) -> Section:
        sec = Section("Scie", opened=False)
        self.trails = TrailBox()
        self.trails.changed.connect(self.changed)
        sec.add(self.trails)
        return sec

    def _skeleton_section(self) -> Section:
        sec = Section("Scheletro")
        grid = QGridLayout()
        self.parts = {}
        for n, (key, name) in enumerate(PARTS):
            c = QCheckBox(name)
            c.setChecked(True)
            c.toggled.connect(lambda _=False: self.changed.emit())
            self.parts[key] = c
            grid.addWidget(c, n // 2, n % 2)
        sec.form.addRow("Parti", grid)
        self.points = self._check("Mostra i punti", True)
        self.hip_center = self._check("Mostra il punto al centro del bacino", False)
        sec.form.addRow(self.points)
        sec.form.addRow(self.hip_center)
        self.uncertain = self._combo(UNCERTAIN)
        self.distal = self._check("Nascondi avambracci e piedi se incerti", False)
        sec.form.addRow("Punti incerti", self.uncertain)
        sec.form.addRow(self.distal)
        return sec

    def _far_section(self) -> Section:
        sec = self.far_section = Section("Aspetto del lato lontano", opened=False)
        hint = QLabel("Come si vede il lato lontano, con «Entrambi i lati» o «solo negli intervalli».")
        hint.setWordWrap(True)
        sec.form.addRow(hint)
        self.far_look = self._combo(FAR_LOOKS)
        sec.form.addRow("Aspetto", self.far_look)
        self.far_opacity = self._spin(0.45, 0.1, 1.0, 0.05)
        sec.form.addRow("Opacità", self.far_opacity)
        self.range_list = QListWidget()
        self.range_list.setMaximumHeight(70)
        self.range_list.itemDoubleClicked.connect(
            lambda it: self.goto_requested.emit(self.ranges[self.range_list.row(it)][0]))
        self.add_range = QPushButton("Aggiungi intervallo da I–O")
        self.add_range.clicked.connect(lambda _=False: self.add_range_requested.emit())
        self.del_range = QPushButton("Rimuovi")
        self.del_range.clicked.connect(self._remove_range)
        row = QHBoxLayout()
        row.addWidget(self.add_range)
        row.addWidget(self.del_range)
        self.range_box = QWidget()
        rl = QVBoxLayout(self.range_box)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(QLabel("Il lato lontano si vede solo in questi intervalli (doppio clic: vai):"))
        rl.addWidget(self.range_list)
        rl.addLayout(row)
        sec.form.addRow(self.range_box)
        return sec

    def _lines_section(self) -> Section:
        sec = Section("Linee e punti", opened=False)
        self.width = self._spin(2.0, 0.5, 10.0, 0.5)
        self.opacity = self._spin(0.9, 0.2, 1.0, 0.1)
        self.glow = self._spin(0.0, 0.0, 1.0, 0.1)
        self.shadow = self._check("Ombra sotto le linee", False)
        self.width_l = self._spin(0.0, 0.0, 10.0, 0.5)
        self.width_r = self._spin(0.0, 0.0, 10.0, 0.5)
        for w in (self.width_l, self.width_r):
            w.setSpecialValueText("come le altre")
        self.size = self._spin(3.5, 1.0, 12.0, 0.5)
        self.point_style = self._combo(POINT_STYLES)
        for label, w in (("Spessore linee", self.width), ("Opacità linee", self.opacity),
                         ("Alone luminoso", self.glow), (None, self.shadow),
                         ("Spessore sinistro", self.width_l), ("Spessore destro", self.width_r),
                         ("Dimensione punti", self.size), ("Forma dei punti", self.point_style)):
            sec.form.addRow(label, w) if label else sec.form.addRow(w)
        return sec

    def _color_section(self) -> Section:
        sec = Section("Segmenti e angoli", opened=False)
        form = self.color_form = sec.form
        self.palette = self._combo([(n, n) for n in PALETTES] + [(CUSTOM, CUSTOM)])
        self._palette_icons()
        form.addRow("Linee", self.palette)
        self.custom = [self._swatch(c, t) for c, t in zip(DEFAULT_CUSTOM, ("Sinistro", "Destro", "Centro"))]
        self.custom_row = self._row(self.custom)
        form.addRow("sx · dx · centro", self.custom_row)
        self.point_mode = self._combo(POINT_MODES)
        form.addRow("Punti", self.point_mode)
        self.part_colors = [self._swatch(c, name) for c, (_, name) in zip(DEFAULT_PART_COLORS, PARTS)]
        self.parts_row = self._row(self.part_colors)
        form.addRow("per parte", self.parts_row)
        self.point_color = self._swatch("#ffffff", "Colore dei punti")
        self.single_row = self._row([self.point_color])
        form.addRow("colore unico", self.single_row)
        self.bg = self._swatch("#000000", "Sfondo di «solo scheletro» e dei video affiancati")
        form.addRow("Sfondo scheletro", self.bg)
        self.lists = ColorLists()
        self.lists.changed.connect(self.changed)
        sec.add(self.lists)
        return sec

    def _angles_section(self) -> Section:
        sec = Section("Valori e archi", opened=False)
        self.angles = AnglesBox()
        self.angles.changed.connect(self.changed)
        self.follow = self.angles.follow
        sec.add(self.angles)
        return sec

    def _edits_section(self) -> Section:
        sec = Section("Ritocchi sul video", opened=False)
        undo = QPushButton("Ripristina i ritocchi fatti sul video")
        undo.setToolTip("Rimette in vista e come prima i punti e le linee ritoccati cliccando sul video")
        undo.clicked.connect(lambda _=False: (self.edits.clear(), self._sync()))
        sec.add(undo)
        self.hidden = HiddenList()
        self.hidden.show_requested.connect(lambda k, c: self.edit_element(k, c, show=True))
        sec.add(self.hidden)
        return sec

    def _footer(self) -> QVBoxLayout:
        foot = QVBoxLayout()
        foot.setContentsMargins(6, 4, 6, 6)
        note = QLabel("Il video esportato mostra quello che vedi qui: vista, scheletro, angoli spuntati, traiettoria, scie.")
        note.setWordWrap(True)
        foot.addWidget(note)
        self.export = QPushButton("Esporta video annotato…  [Ctrl+Maiusc+V]")
        self.export.clicked.connect(lambda _=False: self.export_requested.emit())
        set_variant(self.export, "primary")
        foot.addWidget(self.export)
        return foot

    # --- controlli ---------------------------------------------------------------------
    def _palette_icons(self) -> None:
        """Ogni tavolozza mostra i suoi tre colori (sinistro, destro, centro) accanto al nome."""
        self.palette.setView(QListView())          # elenco disegnato dal QSS dell'app, non dal sistema
        self.palette.setIconSize(QSize(42, 14))
        for i in range(self.palette.count()):
            cols = PALETTES.get(self.palette.itemText(i))
            pm = QPixmap(42, 14)
            pm.fill(Qt.GlobalColor.transparent)
            if cols:
                p = QPainter(pm)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                for n, c in enumerate(cols):
                    p.setBrush(QColor(*c))
                    p.setPen(QColor(128, 128, 128, 140))
                    p.drawRoundedRect(n * 14, 1, 12, 12, 3, 3)
                p.end()
            else:                                    # «Personalizzata»: spettro
                p = QPainter(pm)
                for n in range(42):
                    p.setPen(QColor.fromHslF(n / 42, 0.85, 0.55))
                    p.drawLine(n, 1, n, 13)
                p.end()
            self.palette.setItemIcon(i, QIcon(pm))

    def _combo(self, options) -> QComboBox:
        c = QComboBox()
        for text, data in options:
            c.addItem(text, data)
        c.currentIndexChanged.connect(lambda _=0: self._sync())
        c.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        return c

    def _check(self, text: str, on: bool) -> QCheckBox:
        c = QCheckBox(text)
        c.setChecked(on)
        c.toggled.connect(lambda _=False: self.changed.emit())
        return c

    def _spin(self, value: float, lo: float, hi: float, step: float) -> QDoubleSpinBox:
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setSingleStep(step)
        s.setDecimals(1)
        s.setValue(value)
        s.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        s.valueChanged.connect(lambda _v: self.changed.emit())
        return s

    def _swatch(self, color: str, tip: str) -> ColorButton:
        b = ColorButton(color, tip)
        b.changed.connect(lambda _c: self.changed.emit())
        return b

    @staticmethod
    def _row(buttons) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        for b in buttons:
            lay.addWidget(b)
        lay.addStretch(1)
        return w

    def _sync(self) -> None:
        """Mostra solo i controlli che servono alle scelte fatte, poi avvisa del cambiamento."""
        both = self.side.currentData() in (None, "ranges")
        self.far_section.body.setEnabled(both)
        self.far_opacity.setEnabled(both and self.far_look.currentData() == "faded")
        self.range_box.setVisible(self.side.currentData() == "ranges")
        for row, on in ((self.custom_row, self.palette.currentData() == CUSTOM),
                        (self.parts_row, self.point_mode.currentData() == "part"),
                        (self.single_row, self.point_mode.currentData() == "single")):
            self.color_form.setRowVisible(row, on)        # nasconde anche l'etichetta
        if hasattr(self, "lists"):                            # non ancora costruito durante l'avvio
            self.lists.set_line_default(lambda n: "#%02x%02x%02x" % self.style().line_color(n))
        if hasattr(self, "hidden"):                          # non ancora costruito durante l'avvio
            self.hidden.set_items(sorted(self.edits.bone_hidden), sorted(self.edits.point_hidden))
        self.changed.emit()

    # --- intervalli del lato lontano ---------------------------------------------------
    def show_view(self, mode: str) -> None:
        """Aggiorna la scelta mostrata (la vista cambiata dalla barra dei comandi o col tasto V)."""
        self.view_combo.setCurrentIndex(max(0, self.view_combo.findData(mode)))

    def set_fps(self, fps: float) -> None:
        self.fps = fps

    def add_interval(self, first: int, last: int) -> None:
        if last < first:
            first, last = last, first
        self.ranges = sorted({*self.ranges, (first, last)})
        self._fill_ranges()
        self.changed.emit()

    def _remove_range(self) -> None:
        row = self.range_list.currentRow()
        if 0 <= row < len(self.ranges):
            del self.ranges[row]
            self._fill_ranges()
            self.changed.emit()

    def _fill_ranges(self) -> None:
        self.range_list.clear()
        for a, b in self.ranges:
            self.range_list.addItem(f"{format_time(a, self.fps)} – {format_time(b, self.fps)}   "
                                    f"(frame {a + 1}–{b + 1})")

    # --- stile -------------------------------------------------------------------------
    def edit_element(self, kind: str, key: str, *, color: str | None = None, size: float | None = None,
                     hide: bool = False, reset: bool = False, show: bool = False) -> None:
        """Ritocco di un punto ("point") o di una linea ("bone", chiave "a|b") cliccati sul video."""
        e, bone = self.edits, kind == "bone"
        if reset:
            e.reset(kind, key)
            if bone:
                self.lists.bone_over.pop(key, None)
                self.lists.refresh()
        if hide:
            (e.bone_hidden if bone else e.point_hidden).add(key)
        if show:
            (e.bone_hidden if bone else e.point_hidden).discard(key)
        if color is not None:
            if bone:
                self.lists.bone_over[key] = color
                self.lists.refresh()
            else:
                e.point_color[key] = color
        if size is not None:
            (e.bone_width if bone else e.point_size)[key] = size
        self._sync()

    def style(self) -> OverlayStyle:
        return read_style(self)

    def set_style(self, st: OverlayStyle) -> None:
        write_style(self, st)
