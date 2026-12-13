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

    t = sub.add_parser("track", help="seleziona e segue l'atleta (converte il video se serve)")
    t.add_argument("video")
    t.add_argument("--click", help="punto X,Y sull'atleta, in pixel del video convertito; "
                   "senza questa opzione si sceglie con il mouse")
    t.add_argument("--frame", type=int, default=0, help="frame del click (default 0)")
    t.add_argument("--det-model", help="percorso o URL del modello YOLOX (default: rtmlib)")
    t.add_argument("--debug", action="store_true", help="scrive un video di controllo")

    q = sub.add_parser("pose", help="stima le articolazioni dell'atleta tracciato e salva la cache")
    q.add_argument("video")
    q.add_argument("--mode", choices=["lightweight", "balanced", "performance"],
                   default="balanced", help="dimensione del modello RTMPose (default balanced)")
    q.add_argument("--view", default="lateral", help="vista della ripresa (default lateral)")
    q.add_argument("--debug", action="store_true", help="scrive un video con lo scheletro")
    return parser


def _cmd_pose(args: argparse.Namespace) -> int:
    from pathlib import Path

    from kinemetra.io import CacheMeta, save_cache
    from kinemetra.ingest import ingest
    from kinemetra.ingest.frames import iter_frames
    from kinemetra.pose import estimate_video
    from kinemetra.pose.rtmpose import RtmposeBackend
    from kinemetra.tracking.tracker import Track

    res = ingest(args.video)
    video = Path(res.path)
    track_file = video.with_suffix(".track.json")
    if not track_file.is_file():
        raise ValueError(f"Tracking mancante: esegui prima `kinemetra track \"{args.video}\"`.")
    track = Track.from_dict(json.loads(track_file.read_text(encoding="utf-8")))
    backend = RtmposeBackend(args.mode)
    n = res.output.n_frames

    def progress(i: int) -> None:
        if i % 50 == 0:
            print(f"  frame {i}/{n}", file=sys.stderr)

    points = estimate_video(iter_frames(video), track, backend, progress)
    o = res.output
    meta = CacheMeta(fps=o.fps, fps_fraction=o.fps_fraction, n_frames=len(points),
                     model=backend.name, view=args.view, athlete={"start_frame": track.start})
    npz = save_cache(video, points, track, meta)
    conf = points[track.status != 0][:, :17, 2]
    print(f"{npz}\n{len(points)} frame, confidenza media dei punti misurati: "
          f"{float(conf.mean()):.2f}" if conf.size else f"{npz}\nnessun frame tracciato")
    if args.debug:
        from kinemetra.pose.debug import write_pose_video

        dbg = video.with_suffix(".pose-debug.mp4")
        write_pose_video(video, points, dbg, o.fps)
        print(dbg)
    return 0


def _cmd_track(args: argparse.Namespace) -> int:
    from pathlib import Path

    from kinemetra.ingest import ingest
    from kinemetra.ingest.frames import iter_frames, read_frame
    from kinemetra.tracking import RtmlibDetector, track_athlete
    from kinemetra.tracking.detector import DEFAULT_MODEL

    res = ingest(args.video)
    video = res.path
    detector = RtmlibDetector(args.det_model or DEFAULT_MODEL)
    if args.click:
        x, y = (float(v) for v in args.click.split(","))
        click = (x, y)
    else:
        from kinemetra.tracking.debug import pick_click

        first = read_frame(video, args.frame)
        click = pick_click(first, detector.detect(first))
    n = res.output.n_frames

    def progress(i: int) -> None:
        if i % 50 == 0:
            print(f"  frame {i}/{n}", file=sys.stderr)

    track = track_athlete(iter_frames(video), detector, click, args.frame, progress=progress)
    out = Path(video).with_suffix(".track.json")
    out.write_text(json.dumps(track.to_dict()), encoding="utf-8")
    ok = int((track.status == 1).sum())
    est = int((track.status == 2).sum())
    lost = int((track.status == 0).sum()) - args.frame
    print(f"{out}\nrilevato in {ok} frame, stimato in {est}, perso in {lost} su {n}")
    if args.debug:
        from kinemetra.tracking.debug import write_debug_video

        dbg = Path(video).with_suffix(".track-debug.mp4")
        write_debug_video(video, track, dbg, res.output.fps)
        print(dbg)
    return 0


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
    handler = {"probe": _cmd_probe, "ingest": _cmd_ingest, "track": _cmd_track, "pose": _cmd_pose}.get(args.command)
    if handler is None:
        parser.print_help()
        return 0
    from kinemetra.ingest import FFmpegError

    try:
        return handler(args)
    except (FFmpegError, ValueError, RuntimeError) as exc:
        print(f"Errore: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
