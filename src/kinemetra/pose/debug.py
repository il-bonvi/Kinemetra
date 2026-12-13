"""Video di controllo dello scheletro (richiede OpenCV)."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from kinemetra.ingest.frames import _cv2, iter_frames
from kinemetra.pose.skeleton import BONES, INDEX, NAMES

_LEFT, _RIGHT, _CENTER = (255, 160, 0), (0, 160, 255), (200, 200, 200)  # BGR
CONF_OK, CONF_LOW = 0.5, 0.3


def _color(a: str, b: str):
    names = (a, b)
    if all(n.startswith("l_") for n in names):
        return _LEFT
    if all(n.startswith("r_") for n in names):
        return _RIGHT
    return _CENTER


def draw_skeleton(img: np.ndarray, pts: np.ndarray) -> None:
    """Disegna lo scheletro: linea piena se la confidenza e' buona, sottile se bassa."""
    cv2 = _cv2()
    for a, b in BONES:
        pa, pb = pts[INDEX[a]], pts[INDEX[b]]
        c = min(pa[2], pb[2])
        if c < CONF_LOW or np.isnan(pa[:2]).any() or np.isnan(pb[:2]).any():
            continue
        cv2.line(img, (int(pa[0]), int(pa[1])), (int(pb[0]), int(pb[1])), _color(a, b),
                 2 if c >= CONF_OK else 1)
    for name in NAMES:
        p = pts[INDEX[name]]
        if p[2] >= CONF_LOW and not np.isnan(p[:2]).any():
            cv2.circle(img, (int(p[0]), int(p[1])), 3, (0, 255, 0) if p[2] >= CONF_OK else (0, 200, 255), -1)


def write_pose_video(video: str | Path, points: np.ndarray, out: str | Path, fps: float) -> None:
    cv2 = _cv2()
    writer = None
    for i, frame in enumerate(iter_frames(video)):
        if writer is None:
            h, w = frame.shape[:2]
            writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
        if i < len(points):
            draw_skeleton(frame, points[i])
        writer.write(frame)
    if writer is not None:
        writer.release()
