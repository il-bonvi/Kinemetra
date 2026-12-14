"""Menu e scorciatoie della finestra principale."""

from __future__ import annotations

from PySide6.QtGui import QAction, QKeySequence


def build_menus(win) -> None:
    def act(menu, text, keys, fn):
        a = QAction(text, win)
        a.setShortcuts([QKeySequence(k) for k in keys])
        a.triggered.connect(lambda _=False: fn())
        menu.addAction(a)
        win.addAction(a)

    p, an = win.player, win.analysis
    f = win.menuBar().addMenu("&File")
    act(f, "Apri video…", ["Ctrl+O"], win.open_dialog)
    act(f, "Esporta i tagli", ["Ctrl+E"], win.export)
    act(f, "Apri il clip del taglio selezionato", ["Ctrl+Shift+O"], win.open_segment_clip)
    act(f, "Esporta video annotato…", ["Ctrl+Shift+V"], win.export_annotated)
    act(f, "Esci", ["Ctrl+Q"], win.close)
    m = win.menuBar().addMenu("&Riproduzione")
    act(m, "Riproduci / pausa", ["Space", "K"], p.toggle)
    act(m, "Frame indietro", ["Left", "J"], lambda: p.step(-1))
    act(m, "Frame avanti", ["Right"], lambda: p.step(1))
    act(m, "10 frame indietro", ["Shift+Left"], lambda: p.step(-10))
    act(m, "10 frame avanti", ["Shift+Right"], lambda: p.step(10))
    act(m, "Primo frame", ["Home"], lambda: (p.pause(), p.seek(0)))
    act(m, "Ultimo frame", ["End"], lambda: (p.pause(), p.seek(p.n_frames - 1)))
    act(m, "Più lento", ["["], lambda: win.transport.set_speed_index(-1))
    act(m, "Più veloce", ["]"], lambda: win.transport.set_speed_index(1))
    act(m, "Cambia vista (video, scheletro, affiancati)", ["V"], win.transport.cycle_view)
    act(m, "Ripeti tra inizio e fine", ["L"], win.toggle_loop)
    t = win.menuBar().addMenu("&Tagli")
    act(t, "Segna inizio", ["I"], win.set_in)
    act(t, "Segna fine", ["O"], win.set_out)
    act(t, "Vai all'inizio marcato", ["Shift+I"], lambda: win._goto(win.mark_in))
    act(t, "Vai alla fine marcata", ["Shift+O"], lambda: win._goto(win.mark_out))
    act(t, "Aggiungi taglio", ["Return", "Enter"], win.add_segment)
    act(t, "Elimina taglio selezionato", ["Delete"], lambda: win.remove_segment(win.panel.selected()))
    a = win.menuBar().addMenu("&Analisi")
    act(a, "Scegli atleta", ["A"], an.start_pick)
    act(a, "Annulla scelta (atleta, oggetto, scala)", ["Escape"], win.cancel_pick)
    act(a, "Analizza (tracking, posa, angoli)", ["Ctrl+R"], an.analyze)
    act(a, "Esporta angoli in CSV", ["Ctrl+Shift+E"], an.export_csv)
    act(a, "Confronta con un'altra alzata…", ["Ctrl+K"], win.open_compare)
    act(a, "Mostra / nascondi scheletro", ["S"], win.analysis_panel.skeleton.toggle)
    act(a, "Mostra / nascondi angoli sul video", ["D"], win.analysis_panel.show_angles.toggle)
    b = win.menuBar().addMenu("&Bilanciere")
    act(b, "Rileva attrezzi", ["Ctrl+B"], win.bar.detect)
    act(b, "Scegli oggetto da seguire", ["B"], win.bar.start_pick)
    act(b, "Esporta traiettoria in CSV", ["Ctrl+Shift+B"], win.bar.export_csv)
