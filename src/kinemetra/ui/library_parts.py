"""Pezzi della Libreria: avvisi, stati vuoti, elenco delle cartelle illeggibili, scelta dei file video."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from kinemetra.ui.kit import Button

VIDEO_SUFFIXES = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".mts", ".mxf"}


def video_files(urls: list[QUrl]) -> list[str]:
    return [p for p in (u.toLocalFile() for u in urls) if p and Path(p).suffix.lower() in VIDEO_SUFFIXES]


def banner(text: str, action: str, fn) -> QFrame:
    f = QFrame()
    f.setObjectName("Banner")
    row = QHBoxLayout(f)
    row.setContentsMargins(12, 6, 12, 6)
    row.addWidget(QLabel(text), 1)
    b = Button(action, "secondary")
    b.clicked.connect(lambda _c=False: fn())
    row.addWidget(b)
    f.hide()
    return f


def empty_state(title: str, sub: str, action: str, fn) -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
    t = QLabel(title)
    t.setObjectName("EmptyTitle")
    t.setAlignment(Qt.AlignmentFlag.AlignCenter)
    s = QLabel(sub)
    s.setObjectName("Muted")
    s.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay.addWidget(t)
    lay.addWidget(s)
    if action:
        b = Button(action, "primary")
        b.clicked.connect(lambda _c=False: fn())
        lay.addWidget(b, 0, Qt.AlignmentFlag.AlignCenter)
    return w


def fill_problems(frame: QFrame, bad: list[tuple[Path, str]]) -> None:
    """Una riga per cartella illeggibile (con il motivo e «Mostra»), fino a sei."""
    lay = frame.layout()
    for w in frame.findChildren(QWidget):          # anche quelli dentro le righe annidate
        w.setParent(None)
        w.deleteLater()
    while lay.count():
        lay.takeAt(0)
    for folder, reason in bad[:6]:
        row = QHBoxLayout()
        lab = QLabel(f"Cartella illeggibile: {reason}")
        lab.setWordWrap(True)
        btn = Button("Mostra", "ghost")
        btn.clicked.connect(lambda _c=False, f=folder: QDesktopServices.openUrl(QUrl.fromLocalFile(str(f))))
        row.addWidget(lab, 1)
        row.addWidget(btn)
        lay.addLayout(row)
    frame.setVisible(bool(bad))
