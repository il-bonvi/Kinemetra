"""Esporta il video annotato dalla finestra principale: opzioni, destinazione, lavoro in background."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFileDialog

from kinemetra.export.annotated import export_annotated
from kinemetra.ui.export_dialog import ExportDialog


def run_export(win) -> None:
    """Chiede opzioni e file, poi scrive il video con i disegni attualmente scelti nei pannelli."""
    ctrl, bar = win.analysis, win.bar
    if win.working is None or win._worker:
        return
    data = ctrl.export_overlay()
    bar_data = bar.export_overlay()
    if data is None and bar_data is None:
        win.statusBar().showMessage("Niente da disegnare: prima analizza il video o segui il bilanciere.")
        return
    has_range = win.mark_in is not None and win.mark_out is not None and win.mark_out > win.mark_in
    dlg = ExportDialog(bar_data is not None, has_range, win.analysis_panel.skeleton_side_value(), win)
    if not dlg.exec():
        return
    opt = dlg.options(win.mark_in, win.mark_out)
    if data is None:
        from kinemetra.export.annotated import OverlayData
        data = OverlayData()
        opt.skeleton = opt.angles = False
    if bar_data is not None:
        data.bar_path, data.bar_size, data.bar_valid, data.bar_marks = bar_data
    stem = win.working.name.removesuffix(".kinemetra.mp4")
    suffix = {"overlay": "annotato", "black": "scheletro", "side": "affiancato"}[opt.mode]
    default = str(win.working.with_name(f"{stem}.{suffix}.mp4"))
    path, _ = QFileDialog.getSaveFileName(win, "Salva il video annotato", default, "Video MP4 (*.mp4)")
    if not path:
        return
    video, info = win.working, win.player
    size = (ctrl.info.width, ctrl.info.height)
    fps, n = info.fps, info.n_frames

    def job(report):
        return export_annotated(video, path, fps, n, size, data, opt,
                                progress=lambda i, total: i % 5 == 0 and report(
                                    f"Scrivo il video {i}/{total}…", i / total))

    win._run(job, lambda out: win.statusBar().showMessage(f"Video salvato: {Path(out).name}"))
