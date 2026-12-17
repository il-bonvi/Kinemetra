"""Scelta del dispositivo di calcolo (GPU o CPU) per i modelli ONNX."""

from __future__ import annotations

import os
import warnings

CHOICES = ("auto", "gpu", "cpu")
_pref = os.environ.get("KINEMETRA_DEVICE", "auto").lower()
if _pref not in CHOICES:
    _pref = "auto"


def set_preference(pref: str) -> None:
    """Imposta la scelta: `auto` (GPU se c'e', altrimenti CPU), `gpu` o `cpu`."""
    global _pref
    if pref not in CHOICES:
        raise ValueError(f"Dispositivo non valido: {pref} (scegli tra {', '.join(CHOICES)}).")
    _pref = pref


def preference() -> str:
    return _pref


def gpu_available() -> bool:
    """True se ONNX Runtime ha il provider CUDA (serve `onnxruntime-gpu`)."""
    try:
        import onnxruntime
    except ImportError:
        return False
    preload_dlls = getattr(onnxruntime, "preload_dlls", None)
    if preload_dlls is not None:
        preload_dlls()
    return "CUDAExecutionProvider" in onnxruntime.get_available_providers()


def resolve(pref: str | None = None) -> str:
    """Dispositivo da passare a rtmlib: `cuda` o `cpu`."""
    pref = pref or _pref
    if pref == "cpu":
        return "cpu"
    if gpu_available():
        return "cuda"
    if pref == "gpu":
        warnings.warn("GPU richiesta ma non disponibile (serve onnxruntime-gpu): uso la CPU.")
    return "cpu"


def label(pref: str | None = None) -> str:
    return "GPU (CUDA)" if resolve(pref) == "cuda" else "CPU"
