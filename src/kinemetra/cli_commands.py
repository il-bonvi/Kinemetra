"""Comandi della CLI: ingest, tracking, posa, processing."""

from __future__ import annotations

import argparse
import json
import sys


def cmd_process(args: argparse.Namespace) -> int:
    from pathlib import Path

    import numpy as np

    from kinemetra.io import load_cache
    from kinemetra.ingest import ingest
    from kinemetra.pose.skeleton import MEASURED, INDEX
    from kinemetra.processing import process

    ing = ingest(args.video)
    video, size = Path(ing.path), (ing.output.width, ing.output.height)
    raw, _track, meta = load_cache(video)
    res = process(raw, meta.fps, cutoff_hz=args.cutoff, filter_on=not args.no_filter,
                  frame_size=size, track=_track)
    tracked = ~np.isnan(raw[:, 0, 0])
    print(f"lato vicino: {res.side}, direzione: "
          f"{ {1: 'destra', -1: 'sinistra', 0: 'non nota'}[res.facing] }, frame con atleta: "
          f"{int(tracked.sum())}/{len(raw)}")
    print("punto           riempiti  non affidabili (% dei frame con atleta)")
    for name in MEASURED:
        j = INDEX[name]
        print(f"{name:<14} {100 * res.filled[tracked, j].mean():8.1f}  "
              f"{100 * res.unreliable[tracked, j].mean():8.1f}")
    if args.debug:
        from kinemetra.pose.debug import write_pose_video

        dbg = video.with_suffix(".process-debug.mp4")
        write_pose_video(video, res.points, dbg, meta.fps)
        print(dbg)
    return 0


def cmd_pose(args: argparse.Namespace) -> int:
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


def cmd_track(args: argparse.Namespace) -> int:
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


def cmd_probe(args: argparse.Namespace) -> int:
    from kinemetra.ingest import probe

    info = probe(args.video)
    if args.json:
        print(json.dumps(info.to_dict(), indent=2))
    else:
        d = info.to_dict()
        for k, v in d.items():
            print(f"{k:>10}: {v}")
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    from kinemetra.ingest import ingest

    res = ingest(args.video, args.output, gop=args.gop, crf=args.crf, force=args.force)
    o = res.output
    state = "gia' presente, riutilizzato" if res.reused else "creato"
    print(f"{res.path} ({state})")
    print(f"{o.width}x{o.height} @ {o.fps_fraction} fps, {o.n_frames} frame, "
          f"VFR originale: {'si' if res.source.is_vfr else 'no'}")
    return 0


def cmd_ui(args: argparse.Namespace) -> int:
    try:
        from kinemetra.ui.app import run
    except ImportError as exc:
        raise RuntimeError('Interfaccia non disponibile: esegui pip install -e ".[ui]"') from exc
    return run(args.video)
