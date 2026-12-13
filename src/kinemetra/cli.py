"""Interfaccia a riga di comando di Kinemetra."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from kinemetra import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kinemetra",
        description="Analisi 2D delle alzate da video (angoli nel piano dell'immagine).",
    )
    parser.add_argument("--version", action="version", version=f"kinemetra {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="comando")

    p = sub.add_parser("probe", help="mostra i metadati di un video (fps, VFR, rotazione)")
    p.add_argument("video")
    p.add_argument("--json", action="store_true", help="output JSON")

    i = sub.add_parser("ingest", help="converte il video a H.264, frame rate costante, GOP corto")
    i.add_argument("video")
    i.add_argument("-o", "--output", help="file di destinazione (default: <video>.kinemetra.mp4)")
    i.add_argument("--gop", type=int, default=8, help="lunghezza GOP in frame (default 8)")
    i.add_argument("--crf", type=int, default=18, help="qualita' x264, piu' basso = migliore")
    i.add_argument("--force", action="store_true", help="riconverte anche se esiste gia'")
    return parser


def _cmd_probe(args: argparse.Namespace) -> int:
    from kinemetra.ingest import probe

    info = probe(args.video)
    if args.json:
        print(json.dumps(info.to_dict(), indent=2))
    else:
        d = info.to_dict()
        for k, v in d.items():
            print(f"{k:>10}: {v}")
    return 0


def _cmd_ingest(args: argparse.Namespace) -> int:
    from kinemetra.ingest import ingest

    res = ingest(args.video, args.output, gop=args.gop, crf=args.crf, force=args.force)
    o = res.output
    state = "gia' presente, riutilizzato" if res.reused else "creato"
    print(f"{res.path} ({state})")
    print(f"{o.width}x{o.height} @ {o.fps_fraction} fps, {o.n_frames} frame, "
          f"VFR originale: {'si' if res.source.is_vfr else 'no'}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = {"probe": _cmd_probe, "ingest": _cmd_ingest}.get(args.command)
    if handler is None:
        parser.print_help()
        return 0
    from kinemetra.ingest import FFmpegError

    try:
        return handler(args)
    except (FFmpegError, ValueError) as exc:
        print(f"Errore: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
