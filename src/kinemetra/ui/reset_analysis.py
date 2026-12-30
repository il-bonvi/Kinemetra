"""Azzera l'analisi di un video: i file vanno nel Cestino, solo dopo conferma scritta."""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QFile
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QLineEdit, QPushButton, QVBoxLayout

WORD = "AZZERA"
# suffisso accanto al video -> cosa contiene. Il video e le esportazioni (CSV, mp4) non compaiono.
KINDS = {
    ".npz": "punti della posa", ".json": "dati dell'analisi", ".track.json": "tracking dell'atleta",
    ".corr.json": "correzioni manuali", ".reps.json": "ripetizioni segnate",
    ".bar.json": "traiettoria del bilanciere", ".discs.json": "dischi annotati",
}


def analysis_files(video: Path) -> list[tuple[Path, str]]:
    """File di analisi esistenti di questo video (solo nomi esatti, più le loro copie .bak)."""
    stem = video.with_suffix("").name
    kinds = {stem + suffix: label for suffix, label in KINDS.items()}
    found = []
    for f in sorted(video.parent.iterdir()):
        label = kinds.get(re.sub(r"\.bak$", "", f.name))
        if label and f.is_file() and f != video:
            found.append((f, label + (" (copia)" if f.name.endswith(".bak") else "")))
    return found


class ResetDialog(QDialog):
    def __init__(self, video: Path, files: list[tuple[Path, str]], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Azzera analisi")
        lay = QVBoxLayout(self)
        listed = "\n".join(f"•  {label}  —  {f.name}" for f, label in files)
        text = QLabel(f"Video: {video.name}\n\nVerranno spostati nel Cestino:\n{listed}\n\n"
                      "Il video, i tagli e i file esportati restano.\n\n"
                      f"Per confermare scrivi {WORD}:")
        text.setWordWrap(True)
        lay.addWidget(text)
        self.edit = QLineEdit()
        lay.addWidget(self.edit)
        box = QDialogButtonBox()
        cancel = QPushButton("Annulla")
        self.confirm = QPushButton("Sposta nel Cestino")
        self.confirm.setEnabled(False)
        self.confirm.setAutoDefault(False)        # Invio non conferma mai
        cancel.setDefault(True)
        box.addButton(cancel, QDialogButtonBox.ButtonRole.RejectRole)
        box.addButton(self.confirm, QDialogButtonBox.ButtonRole.AcceptRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)
        self.edit.textChanged.connect(lambda t: self.confirm.setEnabled(t.strip() == WORD))


def reset_analysis(win) -> None:
    say = win.statusBar().showMessage
    video = win.working
    if video is None or win._worker:
        say("Apri un video e attendi la fine delle operazioni in corso.")
        return
    files = analysis_files(video)
    if not files:
        say("Questo video non ha analisi da azzerare.")
        return
    win.player.pause()
    if ResetDialog(video, files, win).exec() != QDialog.DialogCode.Accepted:
        return
    failed = [f.name for f, _label in files if not QFile.moveToTrash(str(f))]  # mai cancellazione definitiva
    win.open_path(str(video))                     # ricarica tutto da ciò che resta su disco
    if failed:
        # il messaggio di apertura coprirebbe la barra di stato: serve un avviso vero
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.warning(win, "Azzera analisi",
                            "Non è stato possibile spostare nel Cestino:\n" + "\n".join(failed))
