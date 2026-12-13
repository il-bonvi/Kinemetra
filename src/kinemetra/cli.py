"""Interfaccia a riga di comando di Kinemetra."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from kinemetra import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kinemetra",
        description="Analisi 2D delle alzate da video (angoli nel piano dell'immagine).",
    )
    parser.add_argument("--version", action="version", version=f"kinemetra {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    parser.parse_args(argv)
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
