"""Avvio dell'interfaccia."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from kinemetra.ui import catalog_flow, errors, theme
from kinemetra.ui.main_window import MainWindow


def run(video: str | None = None) -> int:
    app = QApplication.instance() or QApplication(sys.argv[:1])
    theme.apply(app)
    win = MainWindow()
    win.gate = lambda path: catalog_flow.ensure(win, path)
    errors.install(win)
    win.show()
    if video:
        win.open_path(video)
    return app.exec()
