"""Comando della CLI: addestramento del rilevatore dei dischi."""

from __future__ import annotations

import argparse
from pathlib import Path


def cmd_train_discs(args: argparse.Namespace) -> int:
    from kinemetra.training.discs_train import train_discs

    dataset = Path(args.dataset)
    out = Path(args.output) if args.output else dataset.resolve().parent / "modello-dischi"
    model = train_discs(dataset, out, epochs=args.epochs, batch=args.batch, device=args.train_device)
    print(f"Modello pronto: {model}")
    return 0
