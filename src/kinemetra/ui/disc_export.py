"""Menu «Esporta il dataset dei dischi»: cartella, avanzamento e riepilogo."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QProgressDialog

from kinemetra.training.discs_coco import Report, export_discs, videos_with_discs
from kinemetra.ui import catalog_flow


def summary(r: Report, out: Path) -> str:
    if not r.frames:
        text = "Nessun frame da esportare: servono dischi disegnati o confermati."
    else:
        text = (f"{r.frames} frame e {r.discs} dischi da {r.videos} video "
                f"({r.val_videos} tenuti per la verifica).\n{out}")
        if r.videos < 2:
            text += "\n\nCon un solo video non c'è verifica: servono almeno due video diversi."
        if r.single:
            text += (f"\n\n{r.single} frame hanno un disco solo: se nell'immagine se ne vedono altri, "
                     "segnali tutti, altrimenti il modello impara che sono sfondo.")
    if r.unchecked:
        text += f"\n\n{r.unchecked} frame gialli (non confermati) lasciati fuori."
    if r.problems:
        text += "\n\nProblemi:\n" + "\n".join(r.problems[:5])
    return text


def export_disc_dataset(win) -> None:
    catalog = catalog_flow.saved()
    roots = [catalog.root] if catalog is not None else []
    if win.discs.video is not None:
        roots.append(win.discs.video.parent)          # anche un video aperto fuori dal catalogo
    if not roots:
        win.statusBar().showMessage("Apri un video o scegli la cartella del catalogo.")
        return
    cfg = QSettings("Kinemetra", "Kinemetra")
    folder = QFileDialog.getExistingDirectory(win, "Cartella per il dataset dei dischi",
                                              str(cfg.value("disc_dataset_dir", "")))
    if not folder:
        return
    cfg.setValue("disc_dataset_dir", folder)
    out = Path(folder) / "dischi"
    bar = QProgressDialog("Esporto il dataset…", "Ferma", 0, 1, win)
    bar.setWindowModality(Qt.WindowModality.WindowModal)
    bar.setMinimumDuration(300)

    def progress(done: int, total: int) -> bool:
        bar.setMaximum(total)
        bar.setValue(done)
        QApplication.processEvents()
        return not bar.wasCanceled()

    try:
        report = export_discs(videos_with_discs(*roots), out, progress)
    except OSError as exc:
        QMessageBox.warning(win, "Dataset dei dischi", f"Export non riuscito: {exc}")
        return
    finally:
        bar.close()
    QMessageBox.information(win, "Dataset dei dischi", summary(report, out))
