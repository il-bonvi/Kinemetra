"""Addestra RF-DETR Nano sul dataset dei dischi ed esporta il modello in ONNX.

PyTorch e `rfdetr` si importano solo qui: servono per addestrare, non per usare l'app.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from kinemetra.training.discs_coco import ANNOTATIONS, SPLITS

MODEL_NAME = "dischi.onnx"
BEST = "checkpoint_best_total.pth"
EFFECTIVE_BATCH = 16           # frame per aggiornamento dei pesi, accumulando i passi


def check_dataset(dataset: Path) -> dict[str, int]:
    """Frame per parte; errore chiaro se l'addestramento non può partire."""
    counts = {}
    for split in SPLITS:
        path = dataset / split / ANNOTATIONS
        try:
            counts[split] = len(json.loads(path.read_text(encoding="utf-8"))["images"])
        except (OSError, ValueError, KeyError) as exc:
            raise ValueError(f"Dataset non valido, non leggo {path}: riesporta i dischi dall'app.") from exc
        if not counts[split]:
            raise ValueError(f"Nessun frame in «{split}»: servono dischi confermati in almeno due video diversi.")
    return counts


def _load_rfdetr(device: str):
    try:
        import torch
        from rfdetr import RFDETRNano
    except ImportError as exc:
        raise RuntimeError('Mancano le librerie di addestramento: pip install -e ".[train]"') from exc
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("PyTorch non vede la GPU: installa la versione CUDA di torch e torchvision "
                           "(vedi README), oppure prova con --device cpu.")
    return RFDETRNano


def train_discs(dataset: str | Path, out_dir: str | Path, epochs: int = 60, batch: int = 4,
                device: str = "cuda") -> Path:
    """Restituisce il percorso di `dischi.onnx` dentro `out_dir`."""
    if epochs < 1 or batch < 1:
        raise ValueError("Epoche e batch devono essere almeno 1.")
    dataset, out = Path(dataset).resolve(), Path(out_dir).resolve()
    counts = check_dataset(dataset)
    model_class = _load_rfdetr(device)
    print(f"Frame: {counts['train']} per addestrare, {counts['valid']} per la verifica.")
    model_class(device=device).train(
        dataset_dir=str(dataset), output_dir=str(out), epochs=epochs, batch_size=batch,
        grad_accum_steps=max(1, EFFECTIVE_BATCH // batch), device=device, run_test=False, tensorboard=False,
    )
    best = out / BEST
    if not best.is_file():
        raise RuntimeError(f"Addestramento finito senza un modello migliore ({best} non c'è).")
    export_dir = out / "onnx"
    shutil.rmtree(export_dir, ignore_errors=True)
    model_class.from_checkpoint(best, device=device).export(output_dir=str(export_dir))
    found = sorted(export_dir.glob("*.onnx"))
    if not found:
        raise RuntimeError(f"Export ONNX non riuscito: nessun file in {export_dir}.")
    return Path(shutil.copy2(found[0], out / MODEL_NAME))
