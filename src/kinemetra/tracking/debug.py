"""Selezione interattiva col mouse e video di controllo del tracking (richiede OpenCV)."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from kinemetra.ingest.frames import _cv2, iter_frames
from kinemetra.tracking.tracker import DETECTED, PREDICTED, Track

_GREEN, _ORANGE, _GRAY = (0, 200, 0), (0, 140, 255), (160, 160, 160)


def pick_click(frame: np.ndarray, boxes: np.ndarray) -> tuple[float, float]:
    """Mostra il frame con le persone rilevate e restituisce il punto cliccato."""
    cv2 = _cv2()
    img = frame.copy()
    for b in np.asarray(boxes).reshape(-1, 4):
        cv2.rectangle(img, (int(b[0]), int(b[1])), (int(b[2]), int(b[3])), _GRAY, 2)
    scale = min(1.0, 1280 / img.shape[1], 720 / img.shape[0])
    shown = cv2.resize(img, None, fx=scale, fy=scale) if scale < 1 else img
    clicked: list[tuple[float, float]] = []

    def on_mouse(event, x, y, *_):
        if event == cv2.EVENT_LBUTTONDOWN:
            clicked.append((x / scale, y / scale))

    title = "Kinemetra: clicca sull'atleta (ESC per annullare)"
    cv2.namedWindow(title)
    cv2.setMouseCallback(title, on_mouse)
    while not clicked:
        cv2.imshow(title, shown)
        if cv2.waitKey(30) == 27:
            cv2.destroyAllWindows()
            raise ValueError("Selezione annullata.")
    cv2.destroyAllWindows()
    return clicked[0]


def write_debug_video(video: str | Path, track: Track, out: str | Path, fps: float) -> None:
    """Video di controllo: riquadro verde = rilevato, arancione = stimato."""
    cv2 = _cv2()
    writer = None
    for i, frame in enumerate(iter_frames(video)):
        if writer is None:
            h, w = frame.shape[:2]
            writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
        if i < len(track.boxes) and track.status[i] in (DETECTED, PREDICTED):
            b = track.boxes[i]
            color = _GREEN if track.status[i] == DETECTED else _ORANGE
            cv2.rectangle(frame, (int(b[0]), int(b[1])), (int(b[2]), int(b[3])), color, 2)
        writer.write(frame)
    if writer is not None:
        writer.release()
