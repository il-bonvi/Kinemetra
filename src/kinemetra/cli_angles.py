"""Comando `angles`: angoli di un preset dai punti in cache."""

from __future__ import annotations

import argparse
from pathlib import Path


def cmd_angles(args: argparse.Namespace) -> int:
    from kinemetra.angles import compute_angles, load_preset
    from kinemetra.ingest import ingest
    from kinemetra.io import load_cache
    from kinemetra.processing import process
    from kinemetra.workflow import summarize, write_csv

    ing = ingest(args.video)
    video, size = Path(ing.path), (ing.output.width, ing.output.height)
    raw, _track, meta = load_cache(video)
    proc = process(raw, meta.fps, cutoff_hz=args.cutoff, filter_on=not args.no_filter,
                   frame_size=size, track=_track)
    preset = load_preset(args.preset)
    facing = {"right": 1, "left": -1}.get(args.facing)
    res = compute_angles(proc, preset, side=args.side, facing=facing, internal=not args.clinical)

    name = {1: "destra", -1: "sinistra"}[res.facing]
    conv = "angolo interno (180 = estensione)" if res.internal else "clinico (0 = estensione)"
    print(f"preset {preset.name} · lato vicino {proc.side} · atleta rivolto a {name} · {conv}")
    print("angoli 2D nel piano dell'immagine")
    print(f"{'angolo':<12}{'min':>8}{'frame':>7}{'max':>8}{'frame':>7}")
    for key, e in summarize(res).items():
        if e is None:
            print(f"{key:<12}  nessun valore")
            continue
        note = "" if e.reliable else "  (non affidabile)"
        print(f"{key:<12}{e.minimum:8.1f}{e.frame_min:7d}{e.maximum:8.1f}{e.frame_max:7d}{note}")
    if args.csv:
        out = write_csv(video.with_suffix(".angles.csv"), res, meta.fps)
        print(out)
    return 0
