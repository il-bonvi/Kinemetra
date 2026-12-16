"""Rilevatore di persone: interfaccia e adattatore a rtmlib (YOLOX, Apache-2.0)."""

from __future__ import annotations

from typing import Protocol

import numpy as np

# Modello "balanced" di rtmlib (scaricato al primo uso nella cache di rtmlib).
DEFAULT_MODEL = (
    "https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/"
    "yolox_m_8xb8-300e_humanart-c2c7a14a.zip"
)


class PersonDetector(Protocol):
    def detect(self, frame_bgr: np.ndarray) -> np.ndarray:
        """Riquadri delle persone: array (N, 4) con (x1, y1, x2, y2) in pixel."""
        ...


class RtmlibDetector:
    """YOLOX via rtmlib/ONNX Runtime (GPU o CPU, vedi `device.py`). Richiede l'extra `pose`."""

    def __init__(self, model: str = DEFAULT_MODEL, input_size: tuple[int, int] = (640, 640),
                 score_thr: float = 0.5, nms_thr: float = 0.45,
                 device: str | None = None):
        try:
            from rtmlib import YOLOX
        except ImportError as exc:
            raise RuntimeError(
                'rtmlib non installato: esegui pip install -e ".[pose]"'
            ) from exc
        from kinemetra.device import resolve

        self.device = resolve(device)
        self._model = YOLOX(model, model_input_size=input_size, det_mode="human",
                            score_thr=score_thr, nms_thr=nms_thr, backend="onnxruntime",
                            device=self.device)

    def detect(self, frame_bgr: np.ndarray) -> np.ndarray:
        boxes = np.asarray(self._model(frame_bgr), dtype=float)
        return boxes.reshape(-1, 4)
