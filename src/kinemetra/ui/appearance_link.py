"""Collega la scheda Aspetto alla finestra: ridisegno, intervalli del lato lontano, salvataggio per video
(aspetto e curve spente del grafico)."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from kinemetra.ui.element_popup import open_element_dialog
from kinemetra.ui.overlay_style import OverlayStyle


def look_path(video: Path) -> Path:
    """Impostazioni di aspetto accanto al video di lavoro (`x.kinemetra.look.json`)."""
    return video.with_suffix(".look.json")


def connect_appearance(win) -> None:
    ap = win.appearance
    ap.changed.connect(win.analysis.redraw_overlay)
    win.analysis.angle_keys.connect(ap.lists.set_angles)
    ap.changed.connect(lambda: save_look(win))
    win.analysis_panel.visibility_changed.connect(lambda: save_look(win))
    ap.add_range_requested.connect(lambda: add_range(win))
    ap.view_requested.connect(win.transport.set_view)
    win.view.element_clicked.connect(lambda kind, key, pos: open_element_dialog(win, kind, key, pos))
    win.transport.view_changed.connect(ap.show_view)
    ap.goto_requested.connect(lambda i: (win.player.pause(), win.player.seek(i)))


def add_range(win) -> None:
    """Aggiunge l'intervallo tra I e O (se non sono segnati, avvisa)."""
    if win.mark_in is None or win.mark_out is None or win.mark_out < win.mark_in:
        win.statusBar().showMessage("Segna prima inizio (I) e fine (O) dell'intervallo.")
        return
    win.appearance.add_interval(win.mark_in, win.mark_out)


def save_look(win) -> None:
    if win.working is None:
        return
    try:
        data = win.appearance.style().to_dict()
        data["hidden_curves"] = sorted(win.analysis_panel.hidden_curves)
        look_path(win.working).write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass


def load_look(win) -> None:
    """All'apertura di un video: ripristina l'aspetto salvato per quel video (altrimenti quello attuale)."""
    win.appearance.set_fps(win.player.fps)
    p = look_path(win.working)
    if not p.is_file():
        win.appearance.set_style(replace(win.appearance.style(), far_ranges=()))  # gli intervalli sono del video
        return
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        st = OverlayStyle.from_dict(data)
        if "hidden_curves" in data:       # prima dello stile: applicarlo riscrive il file
            win.analysis_panel.set_hidden_curves({str(k) for k in data["hidden_curves"]})
        win.appearance.set_style(st)
        win.analysis.redraw_curves()
    except Exception:             # file di aspetto rovinato o di un'altra versione: si ignora
        win.statusBar().showMessage("Impostazioni di aspetto di questo video non leggibili: uso quelle attuali.")
