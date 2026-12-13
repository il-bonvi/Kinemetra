"""Comando `angles`: angoli di un preset dai punti in cache."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np


def cmd_angles(args: argparse.Namespace) -> int:
    from kinemetra.angles import compute_angles, load_preset
    from kinemetra.ingest import ingest
    from kinemetra.io import load_cache
    from kinemetra.processing import process

    ing = ingest(args.video)
    video, size = Path(ing.path), (ing.output.width, ing.output.height)
    raw, _track, meta = load_cache(video)
    proc = process(raw, meta.fps, cutoff_hz=args.cutoff, filter_on=not args.no_filter,
                   frame_size=size, track=_track)
    preset = load_preset(args.preset)
    facing = {"right": 1, "left": -1}.get(args.facing)
    res = compute_angles(proc, preset, side=args.side, facing=facing, internal=args.internal)

    name = {1: "destra", -1: "sinistra"}[res.facing]
    conv = "angolo interno (180 = estensione)" if res.internal else "clinica (0 = estensione)"
    print(f"preset {preset.name} · lato vicino {proc.side} · atleta rivolto a {name} · {conv}")
    print("angoli 2D nel piano dell'immagine")
    print(f"{'angolo':<12}{'min':>8}{'frame':>7}{'max':>8}{'frame':>7}")
    for key, v in res.values.items():
        ok = np.isfinite(v) & ~res.unreliable[key]
        note = ""
        if not ok.any():
            ok, note = np.isfinite(v), "  (non affidabile)"
        if not ok.any():
            print(f"{key:<12}  nessun valore")
            continue
        w = np.where(ok, v, np.nan)
        i0, i1 = int(np.nanargmin(w)), int(np.nanargmax(w))
        print(f"{key:<12}{w[i0]:8.1f}{i0:7d}{w[i1]:8.1f}{i1:7d}{note}")
    if args.csv:
        out = video.with_suffix(".angles.csv")
        keys = list(res.values)
        with out.open("w", newline="", encoding="utf-8") as fh:
            wr = csv.writer(fh)
            wr.writerow(["frame", "time_s"] + keys + [k + "_unreliable" for k in keys])
            for i in range(len(raw)):
                wr.writerow([i, f"{i / meta.fps:.4f}"]
                            + ["" if np.isnan(res.values[k][i]) else f"{res.values[k][i]:.2f}" for k in keys]
                            + [int(res.unreliable[k][i]) for k in keys])
        print(out)
    return 0
