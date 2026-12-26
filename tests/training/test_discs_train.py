import json
import sys
import types
from pathlib import Path

import pytest

from kinemetra.training.discs_train import check_dataset, train_discs


def _dataset(root, train=2, valid=1):
    for split, n in (("train", train), ("valid", valid)):
        (root / split).mkdir(parents=True)
        (root / split / "_annotations.coco.json").write_text(json.dumps({"images": [{}] * n}))
    return root


def test_dataset_must_have_both_parts(tmp_path):
    with pytest.raises(ValueError, match="riesporta"):
        check_dataset(tmp_path)
    with pytest.raises(ValueError, match="due video"):
        check_dataset(_dataset(tmp_path / "d", valid=0))


def test_train_then_export_best(tmp_path, monkeypatch):
    calls = {}

    class Fake:
        def __init__(self, **kw):
            pass

        def train(self, **kw):
            calls.update(kw)
            Path(kw["output_dir"]).mkdir(parents=True)
            (Path(kw["output_dir"]) / "checkpoint_best_total.pth").write_bytes(b"p")

        @classmethod
        def from_checkpoint(cls, path, **kw):
            calls["best"] = Path(path).name
            return cls()

        def export(self, output_dir):
            Path(output_dir).mkdir()
            (Path(output_dir) / "rfdetr-nano.onnx").write_bytes(b"onnx")

    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace())
    monkeypatch.setitem(sys.modules, "rfdetr", types.SimpleNamespace(RFDETRNano=Fake))
    model = train_discs(_dataset(tmp_path / "d"), tmp_path / "m", epochs=3, batch=8, device="cpu")
    assert model.name == "dischi.onnx" and model.read_bytes() == b"onnx"
    assert (calls["epochs"], calls["grad_accum_steps"], calls["best"]) == (3, 2, "checkpoint_best_total.pth")
