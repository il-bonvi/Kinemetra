"""Interfaccia a riga di comando di Kinemetra."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from kinemetra import __version__

DEVICE_HELP = "calcolo dei modelli: auto (GPU se c'e', altrimenti CPU), gpu o cpu (default auto)"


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

    t = sub.add_parser("track", help="seleziona e segue l'atleta (converte il video se serve)")
    t.add_argument("video")
    t.add_argument("--click", help="punto X,Y sull'atleta, in pixel del video convertito; "
                   "senza questa opzione si sceglie con il mouse")
    t.add_argument("--frame", type=int, default=0, help="frame del click (default 0)")
    t.add_argument("--det-model", help="percorso o URL del modello YOLOX (default: rtmlib)")
    t.add_argument("--debug", action="store_true", help="scrive un video di controllo")
    t.add_argument("--device", choices=["auto", "gpu", "cpu"], help=DEVICE_HELP)

    q = sub.add_parser("pose", help="stima le articolazioni dell'atleta tracciato e salva la cache")
    q.add_argument("video")
    q.add_argument("--mode", choices=["lightweight", "balanced", "performance"],
                   default="balanced", help="dimensione del modello RTMPose (default balanced)")
    q.add_argument("--view", default="lateral", help="vista della ripresa (default lateral)")
    q.add_argument("--debug", action="store_true", help="scrive un video con lo scheletro")
    q.add_argument("--device", choices=["auto", "gpu", "cpu"], help=DEVICE_HELP)

    r = sub.add_parser("process", help="riempie i buchi, filtra e riassume i punti in cache")
    r.add_argument("video")
    r.add_argument("--cutoff", type=float, default=6.0, help="taglio del filtro in Hz (default 6)")
    r.add_argument("--no-filter", action="store_true", help="solo riempimento buchi")
    r.add_argument("--debug", action="store_true", help="scrive un video con lo scheletro filtrato")

    a = sub.add_parser("angles", help="calcola gli angoli di un preset (stampa min/max, CSV opzionale)")
    a.add_argument("video")
    a.add_argument("--preset", required=True,
                   help="squat, deadlift, lunge, power_clean, olympic oppure un file .yaml")
    a.add_argument("--side", choices=["auto", "left", "right", "both"],
                   help="lato da analizzare (default: quello del preset)")
    a.add_argument("--facing", choices=["right", "left"],
                   help="verso cui e' rivolto l'atleta nell'immagine (default: rilevato)")
    a.add_argument("--clinical", action="store_true",
                   help="angolo clinico (0 = estensione) invece di quello interno (180 = estensione)")
    a.add_argument("--internal", action="store_true", help=argparse.SUPPRESS)  # default, resta per compatibilita'
    a.add_argument("--cutoff", type=float, default=6.0, help="taglio del filtro in Hz (default 6)")
    a.add_argument("--no-filter", action="store_true", help="solo riempimento buchi")
    a.add_argument("--csv", action="store_true", help="scrive <video>.angles.csv")

    n = sub.add_parser("analyze", help="tutto in uno: ingest, tracking, posa (se mancano) e angoli")
    n.add_argument("video")
    n.add_argument("--preset", required=True, help="squat, deadlift, lunge, power_clean, olympic o .yaml")
    n.add_argument("--click", help="punto X,Y sull'atleta (altrimenti scelta col mouse)")
    n.add_argument("--frame", type=int, default=0, help="frame del click (default 0)")
    n.add_argument("--det-model", help="percorso o URL del modello YOLOX")
    n.add_argument("--mode", choices=["lightweight", "balanced", "performance"], default="balanced")
    n.add_argument("--view", default="lateral")
    n.add_argument("--side", choices=["auto", "left", "right", "both"])
    n.add_argument("--facing", choices=["right", "left"])
    n.add_argument("--clinical", action="store_true",
                   help="angolo clinico (0 = estensione) invece di quello interno (180 = estensione)")
    n.add_argument("--internal", action="store_true", help=argparse.SUPPRESS)
    n.add_argument("--cutoff", type=float, default=6.0)
    n.add_argument("--no-filter", action="store_true")
    n.add_argument("--csv", action="store_true")
    n.add_argument("--debug", action="store_true", help="video di controllo di tracking e posa")
    n.add_argument("--device", choices=["auto", "gpu", "cpu"], help=DEVICE_HELP)
    n.add_argument("--retrack", action="store_true", help="rifa tracking e posa")
    n.add_argument("--repose", action="store_true", help="rifa la posa")
    d = sub.add_parser("train-discs", help="addestra il rilevatore dei dischi (serve l'extra [train])")
    d.add_argument("dataset", help="cartella del dataset esportato (quella «dischi»)")
    d.add_argument("-o", "--output", help="cartella del modello (default: modello-dischi accanto al dataset)")
    d.add_argument("--epochs", type=int, default=60, help="epoche (default 60)")
    d.add_argument("--batch", type=int, default=4, help="frame per passo; abbassa se manca memoria (default 4)")
    d.add_argument("--device", dest="train_device", choices=["cuda", "cpu"], default="cuda",
                   help="default cuda; cpu solo per prove, è lentissima")

    u = sub.add_parser("ui", help="apre l'interfaccia (player, marcatori e taglio dei video)")
    u.add_argument("video", nargs="?", help="video da aprire (opzionale)")
    return parser


def _handlers() -> dict:
    from kinemetra import cli_analyze, cli_angles, cli_train, cli_commands as c

    return {"probe": c.cmd_probe, "ingest": c.cmd_ingest, "track": c.cmd_track,
            "pose": c.cmd_pose, "process": c.cmd_process, "angles": cli_angles.cmd_angles,
            "analyze": cli_analyze.cmd_analyze, "ui": c.cmd_ui,
            "train-discs": cli_train.cmd_train_discs}


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = _handlers().get(args.command)
    if handler is None:
        parser.print_help()
        return 0
    from kinemetra.ingest import FFmpegError

    if getattr(args, "device", None):
        from kinemetra.device import set_preference

        set_preference(args.device)
    try:
        return handler(args)
    except (FFmpegError, ValueError, RuntimeError) as exc:
        print(f"Errore: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
