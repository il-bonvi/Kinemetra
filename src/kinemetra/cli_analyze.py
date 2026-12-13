"""Comando `analyze`: ingest, tracking, posa (se mancano) e angoli in un colpo solo."""

from __future__ import annotations

import argparse
from pathlib import Path


def cmd_analyze(args: argparse.Namespace) -> int:
    from kinemetra import cli_angles
    from kinemetra import cli_commands as c
    from kinemetra.ingest import ingest
    from kinemetra.io.cache import cache_paths

    converted = Path(ingest(args.video).path)
    track_file = converted.with_suffix(".track.json")
    npz, js = cache_paths(converted)

    retrack = args.retrack or not track_file.is_file()
    if retrack:
        print("== tracking dell'atleta")
        c.cmd_track(argparse.Namespace(video=args.video, click=args.click, frame=args.frame,
                                       det_model=args.det_model, debug=args.debug))
    else:
        print("== tracking: gia' presente (usa --retrack per rifarlo)")

    if retrack or args.repose or not (npz.is_file() and js.is_file()):
        print("== stima della posa")
        c.cmd_pose(argparse.Namespace(video=args.video, mode=args.mode, view=args.view,
                                      debug=args.debug))
    else:
        print("== posa: gia' presente in cache (usa --repose per rifarla)")

    print("== angoli")
    return cli_angles.cmd_angles(argparse.Namespace(
        video=args.video, preset=args.preset, side=args.side, facing=args.facing,
        internal=args.internal, cutoff=args.cutoff, no_filter=args.no_filter, csv=args.csv))
