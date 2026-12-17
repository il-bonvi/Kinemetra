import sys
from types import SimpleNamespace

import pytest

from kinemetra import device


@pytest.fixture(autouse=True)
def _restore():
    old = device.preference()
    yield
    device.set_preference(old)


def test_cpu_always_cpu(monkeypatch):
    monkeypatch.setattr(device, "gpu_available", lambda: True)
    assert device.resolve("cpu") == "cpu"


def test_auto_uses_gpu_only_if_available(monkeypatch):
    monkeypatch.setattr(device, "gpu_available", lambda: True)
    assert device.resolve("auto") == "cuda"
    monkeypatch.setattr(device, "gpu_available", lambda: False)
    assert device.resolve("auto") == "cpu"


def test_gpu_available_preloads_runtime_dlls(monkeypatch):
    calls = []

    def providers():
        assert calls == ["preload"]
        return ["CUDAExecutionProvider", "CPUExecutionProvider"]

    fake_ort = SimpleNamespace(
        preload_dlls=lambda: calls.append("preload"),
        get_available_providers=providers,
    )
    monkeypatch.setitem(sys.modules, "onnxruntime", fake_ort)

    assert device.gpu_available()
    assert calls == ["preload"]


def test_gpu_without_provider_falls_back_with_warning(monkeypatch):
    monkeypatch.setattr(device, "gpu_available", lambda: False)
    with pytest.warns(UserWarning):
        assert device.resolve("gpu") == "cpu"


def test_invalid_preference():
    with pytest.raises(ValueError):
        device.set_preference("tpu")
