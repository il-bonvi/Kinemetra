"""Rileva le modifiche alla radice del catalogo (anche fatte a mano) e avvisa una volta sola."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal

_DEPTH = 3          # radice / atleta / data / alzata


class RootWatcher(QObject):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._fs = QFileSystemWatcher(self)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(600)                 # raggruppa le raffiche di eventi
        self._timer.timeout.connect(self._fire)
        self._fs.directoryChanged.connect(lambda _p: self._timer.start())
        self._root: Path | None = None

    def watch(self, root: Path | None) -> None:
        self._root = root
        self._rewatch()

    def _fire(self) -> None:
        self._rewatch()
        self.changed.emit()

    def _rewatch(self) -> None:
        old = self._fs.directories()
        if old:
            self._fs.removePaths(old)
        if self._root is None or not self._root.is_dir():
            return
        dirs = []
        base = len(self._root.parts)
        for dirpath, subdirs, _files in os.walk(self._root):
            depth = len(Path(dirpath).parts) - base
            subdirs[:] = [d for d in subdirs if d[0] not in "._"] if depth < _DEPTH else []
            dirs.append(dirpath)
        self._fs.addPaths(dirs)
