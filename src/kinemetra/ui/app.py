"""Avvio dell'interfaccia."""

from __future__ import annotations

import sys

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from kinemetra.ui import catalog_flow, errors
from kinemetra.ui.main_window import MainWindow


def _dark(app: QApplication) -> None:
    app.setStyle("Fusion")
    pal = QPalette()
    for role, rgb in [
        (QPalette.ColorRole.Window, (38, 38, 40)), (QPalette.ColorRole.WindowText, (230, 230, 230)),
        (QPalette.ColorRole.Base, (28, 28, 30)), (QPalette.ColorRole.AlternateBase, (46, 46, 50)),
        (QPalette.ColorRole.Text, (230, 230, 230)), (QPalette.ColorRole.Button, (56, 56, 60)),
        (QPalette.ColorRole.ButtonText, (230, 230, 230)), (QPalette.ColorRole.ToolTipBase, (56, 56, 60)),
        (QPalette.ColorRole.ToolTipText, (230, 230, 230)), (QPalette.ColorRole.Highlight, (60, 130, 220)),
        (QPalette.ColorRole.HighlightedText, (255, 255, 255)), (QPalette.ColorRole.Mid, (90, 90, 96)),
    ]:
        pal.setColor(role, QColor(*rgb))
    app.setPalette(pal)


def run(video: str | None = None) -> int:
    app = QApplication.instance() or QApplication(sys.argv[:1])
    _dark(app)
    win = MainWindow()
    win.gate = lambda path: catalog_flow.ensure(win, path)
    errors.install(win)
    win.show()
    if video:
        win.open_path(video)
    return app.exec()
