"""Scheda Aspetto: cosa e come si disegna (scheletro, angoli). Vale in app e nel video esportato."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGridLayout,
                               QGroupBox, QHBoxLayout, QLabel, QListWidget, QPushButton,
                               QVBoxLayout, QWidget)

from kinemetra.ui.appearance_colors import ColorLists
from kinemetra.ui.angles_box import AnglesBox
from kinemetra.ui.color_button import ColorButton
from kinemetra.ui.element_edits import ElementEdits
from kinemetra.ui.hidden_list import HiddenList
from kinemetra.ui.look_bar import LookBar
from kinemetra.ui.overlay_style import (CUSTOM, DEFAULT_CUSTOM, DEFAULT_PART_COLORS, FAR_LOOKS, FAR_MODES,
                                        PALETTES, PARTS, POINT_MODES, POINT_STYLES, SIDES, UNCERTAIN, OverlayStyle)
from kinemetra.ui.timecode import format_time


class AppearancePanel(QWidget):
    changed = Signal()
    export_requested = Signal()
    add_range_requested = Signal()      # aggiungi l'intervallo tra I e O
    goto_requested = Signal(int)        # vai al primo frame di un intervallo
    view_requested = Signal(str)        # vista in app: video | black | side

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.fps = 25.0
        self.ranges: list[tuple[int, int]] = []
        self.edits = ElementEdits()          # ritocchi a singoli punti e linee (clic sul video)
        lay = QVBoxLayout(self)
        self.looks = LookBar(self.style, self.set_style)
        lay.addWidget(self.looks)
        vbox = QGroupBox("Vista in app")
        vform = QFormLayout(vbox)
        self.view_combo = QComboBox()
        for text, mode in (("Video con scheletro", "video"), ("Solo scheletro", "black"), ("Video e scheletro affiancati", "side")):
            self.view_combo.addItem(text, mode)
        self.view_combo.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.view_combo.activated.connect(lambda i: self.view_requested.emit(self.view_combo.itemData(i)))
        vform.addRow("Vista", self.view_combo)
        lay.addWidget(vbox)
        lay.addWidget(self._skeleton_box())
        lay.addWidget(self._color_box())
        self.lists = ColorLists()
        self.lists.changed.connect(self.changed)
        lay.addWidget(self.lists)
        undo = QPushButton("Ripristina i ritocchi fatti sul video")
        undo.setToolTip("Rimette in vista e come prima i punti e le linee ritoccati cliccando sul video")
        undo.clicked.connect(lambda _=False: (self.edits.clear(), self._sync()))
        lay.addWidget(undo)
        self.hidden = HiddenList()
        self.hidden.show_requested.connect(lambda k, c: self.edit_element(k, c, show=True))
        lay.addWidget(self.hidden)
        self.angles = AnglesBox()
        self.angles.changed.connect(self.changed)
        self.follow = self.angles.follow
        lay.addWidget(self.angles)
        note = QLabel("Quello che vedi nel video, con queste impostazioni, è ciò che viene esportato "
                      "(vista, scheletro, angoli spuntati, traiettoria).")
        note.setWordWrap(True)
        lay.addWidget(note)
        self.export = QPushButton("Esporta video annotato…  [Ctrl+Maiusc+V]")
        self.export.clicked.connect(lambda _=False: self.export_requested.emit())
        lay.addWidget(self.export)
        lay.addStretch(1)
        self._sync()

    # --- costruzione -------------------------------------------------------------------
    def _skeleton_box(self) -> QGroupBox:
        box = QGroupBox("Scheletro")
        form = QFormLayout(box)
        self.side = self._combo(SIDES)
        form.addRow("Lato", self.side)
        self.far = self._combo(FAR_MODES)
        form.addRow("Lato lontano", self.far)
        self.far_look = self._combo(FAR_LOOKS)
        form.addRow("Aspetto lato lontano", self.far_look)
        self.far_opacity = self._spin(0.45, 0.1, 1.0, 0.05)
        form.addRow("Opacità lato lontano", self.far_opacity)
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
        form.addRow(self.range_box)
        grid = QGridLayout()
        self.parts = {}
        for n, (key, name) in enumerate(PARTS):
            c = QCheckBox(name)
            c.setChecked(True)
            c.toggled.connect(lambda _=False: self.changed.emit())
            self.parts[key] = c
            grid.addWidget(c, n // 2, n % 2)
        form.addRow("Parti", grid)
        self.uncertain = self._combo(UNCERTAIN)
        self.distal = self._check("Nascondi avambracci e piedi se incerti", False)
        form.addRow("Punti incerti", self.uncertain)
        form.addRow(self.distal)
        self.width = self._spin(2.0, 0.5, 10.0, 0.5)
        self.size = self._spin(3.5, 1.0, 12.0, 0.5)
        self.points = self._check("Mostra i punti", True)
        self.hip_center = self._check("Mostra il punto al centro del bacino", False)
        self.width_l = self._spin(0.0, 0.0, 10.0, 0.5)
        self.width_r = self._spin(0.0, 0.0, 10.0, 0.5)
        for w in (self.width_l, self.width_r):
            w.setSpecialValueText("come le altre")
        form.addRow("Spessore linee", self.width)
        form.addRow("Spessore sinistro", self.width_l)
        form.addRow("Spessore destro", self.width_r)
        form.addRow("Dimensione punti", self.size)
        form.addRow(self.points)
        form.addRow(self.hip_center)
        return box

    def _color_box(self) -> QGroupBox:
        box = QGroupBox("Colori")
        form = self.color_form = QFormLayout(box)
        self.palette = self._combo([(n, n) for n in PALETTES] + [(CUSTOM, CUSTOM)])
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
        self.point_style = self._combo(POINT_STYLES)
        form.addRow("Forma dei punti", self.point_style)
        self.opacity = self._spin(0.9, 0.2, 1.0, 0.1)
        self.glow = self._spin(0.0, 0.0, 1.0, 0.1)
        self.shadow = self._check("Ombra sotto le linee", False)
        self.bg = self._swatch("#000000", "Sfondo di «solo scheletro» e dei video affiancati")
        form.addRow("Opacità linee", self.opacity)
        form.addRow("Alone luminoso", self.glow)
        form.addRow(self.shadow)
        form.addRow("Sfondo scheletro", self.bg)
        return box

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
        self.far.setEnabled(self.side.currentData() is None)
        self.far_look.setEnabled(self.side.currentData() is None)
        self.far_opacity.setEnabled(self.side.currentData() is None and self.far_look.currentData() == "faded")
        self.range_box.setVisible(self.far.currentData() == "ranges" and self.side.currentData() is None)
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
        return OverlayStyle(
            side=self.side.currentData(), far_mode=self.far.currentData(),
            far_ranges=tuple(self.ranges), far_look=self.far_look.currentData(),
            far_opacity=self.far_opacity.value(), show_hip_center=self.hip_center.isChecked(),
            parts=frozenset(k for k, c in self.parts.items() if c.isChecked()),
            uncertain=self.uncertain.currentData(), hide_distal_uncertain=self.distal.isChecked(),
            palette=self.palette.currentData(), custom=tuple(b.color() for b in self.custom),
            point_mode=self.point_mode.currentData(), part_colors=tuple(b.color() for b in self.part_colors),
            point_color=self.point_color.color(), bone_width=self.width.value(),
            width_left=self.width_l.value(), width_right=self.width_r.value(),
            bone_colors=tuple(self.lists.bone_over.items()), angle_colors=tuple(self.lists.angle_over.items()),
            hidden_angles=tuple(sorted(self.lists.angle_hidden)),
            point_size=self.size.value(), point_style=self.point_style.currentData(),
            line_opacity=self.opacity.value(), glow=self.glow.value(), shadow=self.shadow.isChecked(),
            bg_color=self.bg.color(), show_points=self.points.isChecked(), **self.angles.values(),
            **self.edits.kwargs())

    def set_style(self, st: OverlayStyle) -> None:
        """Imposta i controlli da uno stile salvato (senza emettere un cambiamento per ognuno)."""
        self.blockSignals(True)
        for combo, value in ((self.side, st.side), (self.far, st.far_mode), (self.uncertain, st.uncertain),
                             (self.palette, st.palette), (self.point_mode, st.point_mode),
                             (self.point_style, st.point_style), (self.far_look, st.far_look)):
            combo.blockSignals(True)
            combo.setCurrentIndex(max(0, combo.findData(value)))
            combo.blockSignals(False)
        for key, c in self.parts.items():
            c.blockSignals(True)
            c.setChecked(key in st.parts)
            c.blockSignals(False)
        for w, v in ((self.distal, st.hide_distal_uncertain), (self.points, st.show_points),
                     (self.shadow, st.shadow), (self.hip_center, st.show_hip_center)):
            w.blockSignals(True)
            w.setChecked(v)
            w.blockSignals(False)
        for w, v in ((self.width, st.bone_width), (self.width_l, st.width_left), (self.width_r, st.width_right),
                     (self.size, st.point_size),
                     (self.opacity, st.line_opacity), (self.far_opacity, st.far_opacity), (self.glow, st.glow)):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        for b, c in zip(self.custom, st.custom):
            b.set_color(c)
        for b, c in zip(self.part_colors, st.part_colors):
            b.set_color(c)
        self.point_color.set_color(st.point_color)
        self.bg.set_color(st.bg_color)
        self.angles.load(st)
        self.edits.load(st)
        self.lists.set_overrides(dict(st.bone_colors), dict(st.angle_colors), st.hidden_angles)
        self.ranges = list(st.far_ranges)
        self._fill_ranges()
        self.blockSignals(False)
        self._sync()
