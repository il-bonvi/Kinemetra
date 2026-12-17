"""Adattatore RTMPose (Halpe26, con piedi) via rtmlib/ONNX Runtime (GPU o CPU, vedi `device.py`)."""

from __future__ import annotations

import numpy as np

from kinemetra.pose.skeleton import from_halpe26

_BASE = "https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/"
MODELS = {
    "lightweight": (_BASE + "rtmpose-s_simcc-body7_pt-body7-halpe26_700e-256x192-7f134165_20230605.zip",
                    (192, 256)),
    "balanced": (_BASE + "rtmpose-m_simcc-body7_pt-body7-halpe26_700e-256x192-4d3e73dd_20230605.zip",
                 (192, 256)),
    "performance": (_BASE + "rtmpose-x_simcc-body7_pt-body7-halpe26_700e-384x288-7fb6e239_20230606.zip",
                    (288, 384)),
}


def backend_name(mode: str) -> str:
    """Nome salvato nella cache per un modello standard (serve a capire se va rifatta la posa)."""
    return f"rtmpose-halpe26-{mode}"


class RtmposeBackend:
    def __init__(self, mode: str = "balanced", model: str | None = None,
                 input_size: tuple[int, int] | None = None,
                 device: str | None = None):
        try:
            from rtmlib import RTMPose
        except ImportError as exc:
            raise RuntimeError('rtmlib non installato: esegui pip install -e ".[pose]"') from exc
        from kinemetra.device import resolve

        self.device = resolve(device)
        url, size = MODELS[mode]
        self.name = backend_name(mode) if model is None else f"rtmpose-halpe26-custom:{model}"
        self._model = RTMPose(model or url, model_input_size=input_size or size,
                              backend="onnxruntime", device=self.device)

    def estimate(self, frame_bgr: np.ndarray, box: np.ndarray) -> np.ndarray:
        kpts, scores = self._model(frame_bgr, bboxes=[list(map(float, box))])
        return from_halpe26(kpts[0], scores[0])
