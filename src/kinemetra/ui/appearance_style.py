"""Scheda Aspetto: passaggio tra i controlli e `OverlayStyle` (lettura e impostazione)."""

from __future__ import annotations

from kinemetra.ui.overlay_style import OverlayStyle


def _side_of(choice):
    """Dalla scelta «Lato» (entrambi, vicino, lontano, lontano a intervalli) al lato dello stile."""
    return choice if choice in ("near", "far") else None


def _side_choice(st: OverlayStyle):
    """Dallo stile alla scelta «Lato»; gli stili vecchi (destro/sinistro, lontano nascosto) diventano «vicino»."""
    if st.side in ("left", "right") or (st.side is None and st.far_mode == "never"):
        return "near"
    if st.side is None and st.far_mode == "ranges":
        return "ranges"
    return st.side


def read_style(p) -> OverlayStyle:
    """Lo stile che i controlli di `p` (AppearancePanel) descrivono adesso."""
    return OverlayStyle(
        side=_side_of(p.side.currentData()), far_mode="ranges" if p.side.currentData() == "ranges" else "always",
        far_ranges=tuple(p.ranges), far_look=p.far_look.currentData(),
        far_opacity=p.far_opacity.value(), show_hip_center=p.hip_center.isChecked(),
        parts=frozenset(k for k, c in p.parts.items() if c.isChecked()),
        uncertain=p.uncertain.currentData(), hide_distal_uncertain=p.distal.isChecked(),
        palette=p.palette.currentData(), custom=tuple(b.color() for b in p.custom),
        point_mode=p.point_mode.currentData(), part_colors=tuple(b.color() for b in p.part_colors),
        point_color=p.point_color.color(), bone_width=p.width.value(),
        width_left=p.width_l.value(), width_right=p.width_r.value(),
        bone_colors=tuple(p.lists.bone_over.items()), angle_colors=tuple(p.lists.angle_over.items()),
        hidden_angles=tuple(sorted(p.lists.angle_hidden)),
        point_size=p.size.value(), point_style=p.point_style.currentData(),
        line_opacity=p.opacity.value(), glow=p.glow.value(), shadow=p.shadow.isChecked(),
        bg_color=p.bg.color(), show_points=p.points.isChecked(), **p.angles.values(),
        **p.bar.values(),
        **p.trails.values(),
        **p.edits.kwargs())


def write_style(p, st: OverlayStyle) -> None:
    """Imposta i controlli di `p` da uno stile salvato (senza emettere un cambiamento per ognuno)."""
    p.blockSignals(True)
    for combo, value in ((p.side, _side_choice(st)), (p.uncertain, st.uncertain),
                         (p.palette, st.palette), (p.point_mode, st.point_mode),
                         (p.point_style, st.point_style), (p.far_look, st.far_look)):
        combo.blockSignals(True)
        combo.setCurrentIndex(max(0, combo.findData(value)))
        combo.blockSignals(False)
    for key, c in p.parts.items():
        c.blockSignals(True)
        c.setChecked(key in st.parts)
        c.blockSignals(False)
    for w, v in ((p.distal, st.hide_distal_uncertain), (p.points, st.show_points),
                 (p.shadow, st.shadow), (p.hip_center, st.show_hip_center)):
        w.blockSignals(True)
        w.setChecked(v)
        w.blockSignals(False)
    for w, v in ((p.width, st.bone_width), (p.width_l, st.width_left), (p.width_r, st.width_right),
                 (p.size, st.point_size),
                 (p.opacity, st.line_opacity), (p.far_opacity, st.far_opacity), (p.glow, st.glow)):
        w.blockSignals(True)
        w.setValue(v)
        w.blockSignals(False)
    for b, c in zip(p.custom, st.custom):
        b.set_color(c)
    for b, c in zip(p.part_colors, st.part_colors):
        b.set_color(c)
    p.point_color.set_color(st.point_color)
    p.bg.set_color(st.bg_color)
    p.angles.load(st)
    p.bar.load(st)
    p.trails.load(st)
    p.edits.load(st)
    p.lists.set_overrides(dict(st.bone_colors), dict(st.angle_colors), st.hidden_angles)
    p.ranges = list(st.far_ranges)
    p._fill_ranges()
    p.blockSignals(False)
    p._sync()
