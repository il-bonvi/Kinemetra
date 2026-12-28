"""Disegno del frame corrente del Confronto: viste affiancate o scheletri sovrapposti (`room`: DuelRoom)."""

from __future__ import annotations

import numpy as np
from PySide6.QtGui import QColor

from kinemetra.superpose import pose_at
from kinemetra.ui.duel_bar import place
from kinemetra.ui.duel_canvas import Pose
from kinemetra.ui.duel_graphs import angle_labels
from kinemetra.ui.duel_skeleton import angle_shown
from kinemetra.ui.duel_slot import DuelSlot
from kinemetra.ui.overlay_style import OverlayStyle


def draw_overlay(room, frames) -> None:
    """Gli scheletri scelti sullo stesso fondo (`frames`: uno per riquadro)."""
    ref = room.compared[0][1]
    at = dict(zip(room.slots, frames))
    poses, room.drawn = [], []
    for slot, lift in room.compared:
        if not slot.layer.isChecked():
            continue
        f, origin = at[slot], room.origins[slot]
        flip, scale = lift.facing * ref.facing < 0, room.size.of(slot)
        xy, bad = pose_at(lift, f, origin, flip, scale)
        style = _style(room, slot, lift, True)
        bar = place(room.bar.shape(slot, f, style), origin, flip, scale)
        trails = room.trails.paths(lift, f, origin, flip, scale)
        poses.append(Pose(xy, bad, slot.color, lift.side, style, bar, trails))
        room.drawn.append(slot)
    room.canvas.both = room.far_chip.isChecked()
    room.canvas.set_poses(poses)


def draw_views(room, lifts, frames) -> None:
    """I video affiancati, con scheletro e goniometri."""
    mode = "video" if room.video_chip.isChecked() else "black"
    both = room.far_chip.isChecked()
    for slot, lift, f in zip(room.slots, lifts, frames):
        if lift is None:
            continue
        index = int(round(f))
        if room._shown.get(slot) != index:
            image = room.loader.read(slot, index)
            if image is None:
                continue
            room._shown[slot] = index
            room.set_aspect(image.shape[1] / image.shape[0])
            slot.view.set_frame(image)
            slot.view.set_skeleton(lift.points[index], lift.bad[index])
        style = _style(room, slot, lift, False)
        if slot.view.style != style:
            slot.view.set_style(style)
        if slot.view.view_mode != mode:
            slot.view.set_view_mode(mode)
        shape = room.bar.shape(slot, f, style)
        if shape is None:
            slot.view.set_bar(None)
        else:
            path, current, ring, dot = shape
            slot.view.set_bar(path, current, ring, [], dot)
        trails = room.trails.paths(lift, f, np.zeros(2), False, 1.0)
        slot.view.set_trails(trails, QColor(slot.color))
        angles = []
        if room.gonio_chip.isChecked():
            keys = [k for k in room.graphs.visible_keys() if angle_shown(style, lift, k)]
            angles = angle_labels(lift, index, keys, room.graphs.colors)
        slot.view.set_angles(angles)


def _style(room, slot: DuelSlot, lift, overlaid: bool) -> OverlayStyle:
    base = room.skeleton.style(slot.path, slot.color, None if room.far_chip.isChecked() else lift.side)
    return room.bar.style(base, slot, overlaid)
