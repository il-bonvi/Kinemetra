"""Menu e scorciatoie della finestra principale."""

from __future__ import annotations

import json

from PySide6.QtGui import QAction, QKeySequence

from kinemetra.ui.disc_export import export_disc_dataset
from kinemetra.catalog import UNCATEGORIZED, is_uncategorized
from kinemetra.ui import catalog_flow


def build_menus(win) -> None:
    def act(menu, text, keys, fn):
        a = QAction(text, win)
        a.setShortcuts([QKeySequence(k) for k in keys])
        a.triggered.connect(lambda _=False: fn())
        menu.addAction(a)
        win.addAction(a)

    def either(drawing, otherwise):
        """Stesso tasto, due significati: mentre si disegnano i dischi vale il primo."""
        return lambda: drawing() if win.discs.active else otherwise()

    def history(discs, corrections, reps):
        """Ctrl+Z / Ctrl+Y: dischi se li si disegna, punti se si è in Correggi, altrimenti le rep."""
        def run() -> None:
            if win.discs.active:
                discs()
            elif win.current_panel() is win.correct_panel or not reps():
                corrections()
        return run

    p, an = win.player, win.analysis
    f = win.menuBar().addMenu("&File")
    win.room_menus = {"file": f}
    act(f, "Apri video…", ["Ctrl+O"], win.open_dialog)
    act(f, "Libreria", ["Ctrl+L"], win.go_home)
    act(f, "Confronto", ["Ctrl+K"], win.show_duel)
    act(f, "Torna al video", ["Ctrl+Shift+L"], win.back_to_video)
    act(f, "Importa video…", ["Ctrl+I"], lambda: catalog_flow.start_import(win, []))
    act(f, "Impostazioni del catalogo…", ["Ctrl+,"], lambda: catalog_flow.settings(win))
    act(f, "Esporta i tagli", ["Ctrl+E"], win.export)
    act(f, "Apri il clip del taglio selezionato", ["Ctrl+Shift+O"], win.open_segment_clip)
    act(f, "Esporta video annotato…", ["Ctrl+Shift+V"], win.export_annotated)
    act(f, "Esci", ["Ctrl+Q"], win.close)
    m = win.menuBar().addMenu("&Riproduzione")
    win.room_menus["video"] = [m]
    act(m, "Riproduci / pausa", ["Space"], p.toggle)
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
    st = win.menuBar().addMenu("&Strumenti")
    win.room_menus["video"].append(st)
    for i, (name, keys) in enumerate((("Tagli", "Ctrl+1"), ("Analisi", "Ctrl+2"), ("Correggi", "Ctrl+3"),
                                      ("Bilanciere", "Ctrl+4"), ("Aspetto", "Ctrl+5"))):
        act(st, name, [keys], lambda k=i: win.toggle_tool(k))
    home = QAction("⌂  Home", win)         # voce della barra, prima di File: stessa altezza delle altre
    home.setToolTip("Torna alla Libreria")
    home.triggered.connect(lambda _=False: win.go_home())
    win.home_action = home
    bar = win.menuBar()
    bar.insertAction(bar.actions()[0], home)
    z = win.menuBar().addMenu("&Vista")
    win.room_menus["view"] = z
    act(z, "Mostra/nascondi il grafico degli angoli", ["G"], win.toggle_graph)
    act(z, "Palette dei comandi…", ["Ctrl+P"], win.palette.open)
    act(z, "Schermo intero", ["F11"], win.toggle_fullscreen)
    act(z, "Mostra/nascondi dati sul video", ["H"], win.toggle_hud)
    act(z, "Mostra/nascondi le scie", ["W"], lambda: win.appearance.trails.toggle())
    act(z, "Ingrandisci (rotella sul video)", ["Ctrl++", "Ctrl+="], lambda: win.view.zoom_by(1.5))
    act(z, "Riduci", ["Ctrl+-"], lambda: win.view.zoom_by(1 / 1.5))
    act(z, "Video intero", ["Ctrl+0"], win.view.reset_zoom)
    t = win.menuBar().addMenu("&Tagli")
    win.room_menus["video"].append(t)
    act(t, "Segna inizio", ["I"], win.set_in)
    act(t, "Segna fine", ["O"], win.set_out)
    act(t, "Nuovo taglio qui", ["X"],                        # disegnando i dischi X resta la proposta
        either(lambda: win.bar_panel.discs.hide_guess.toggle(), win.cuts.new_here))
    act(t, "Taglio precedente", ["Up"], lambda: win.cuts.step(-1))
    act(t, "Taglio successivo", ["Down"], lambda: win.cuts.step(1))
    act(t, "Vai all'inizio del taglio o marcato", ["Shift+I"],
        lambda: win.cuts.go_edge("start") if win.cuts.active else win._goto(win.mark_in))
    act(t, "Vai alla fine del taglio o marcata", ["Shift+O"],
        lambda: win.cuts.go_edge("end") if win.cuts.active else win._goto(win.mark_out))
    act(t, "Aggiungi taglio", ["Return", "Enter"], either(lambda: win.discs.confirm(), win.add_segment))
    act(t, "Elimina taglio selezionato", ["Delete"],
        either(lambda: win.discs.editor.delete_selected(), lambda: win.remove_segment(win.panel.selected())))
    rp = win.menuBar().addMenu("Ri&petizioni")
    win.room_menus["video"].append(rp)
    act(rp, "Segna ripetizione", ["M"], win.reps.mark)
    act(rp, "Ripetizione precedente", [",", "PgUp"], lambda: win.reps.step(-1))
    act(rp, "Ripetizione successiva", [".", "PgDown"], lambda: win.reps.step(1))
    act(rp, "Ripeti la ripetizione corrente", ["Shift+L"], win.reps.toggle_loop)
    act(rp, "Punto chiave: metti o togli", ["K"], win.reps.toggle_key)
    act(rp, "Elimina la ripetizione corrente", ["Shift+Delete"], win.reps.remove)
    a = win.menuBar().addMenu("&Analisi")
    win.room_menus["video"].append(a)
    act(a, "Scegli atleta", ["A"], an.start_pick)
    act(a, "Annulla scelta (atleta, scala)", ["Escape"], win.cancel_pick)
    act(a, "Analizza (tracking, posa, angoli)", ["Ctrl+R"], an.analyze)
    act(a, "Ripara posa", [], an.repair_pose)
    act(a, "Annulla riparazione posa", [], an.undo_repair)
    act(a, "Azzera analisi…", [], win.analysis_panel.reset_requested.emit)
    act(a, "Esporta angoli in CSV", ["Ctrl+Shift+E"], an.export_csv)
    act(a, "Confronto dettagliato (punti chiave, metriche)…", ["Ctrl+Shift+K"], win.open_compare)
    act(a, "Mostra / nascondi scheletro", ["S"], win.analysis_panel.skeleton.toggle)
    act(a, "Mostra / nascondi angoli sul video", ["D"], win.analysis_panel.show_angles.toggle)
    c, cr = win.menuBar().addMenu("&Correggi"), win.correct
    win.room_menus["video"].append(c)
    act(c, "Modifica i punti sul video", ["E"], cr.toggle_editing)
    act(c, "Conferma / togli conferma al frame", ["C"], cr.confirm_toggle)
    act(c, "Punto scelto: nascosto / visibile", ["N"], cr.toggle_occluded)
    act(c, "Punto scelto: ripristina", ["R"], cr.restore_point)
    act(c, "Frame: ripristina tutto", ["Shift+R"], cr.restore_frame)
    act(c, "Punto scelto: interpola dal frame corretto precedente", ["P"], cr.interpolate_prev)
    act(c, "Intervallo: segna A", ["A"], lambda: cr.mark("A"))
    act(c, "Intervallo: segna B", ["B"], lambda: cr.mark("B"))
    act(c, "Intervallo: conferma tutti i frame da A a B", ["Ctrl+Return"], cr.confirm_range)
    act(c, "Conferma tutti i frame da confermare", ["Ctrl+Shift+Return"], cr.confirm_pending)
    act(c, "Intervallo: tutti i frame come in A", ["Shift+A"], lambda: cr.fill_from("A"))
    act(c, "Intervallo: tutti i frame come in B", ["Shift+B"], lambda: cr.fill_from("B"))
    act(c, "Vai al frame rivisto precedente", ["Ctrl+Left"], lambda: cr.goto_neighbor(-1))
    act(c, "Vai al frame rivisto successivo", ["Ctrl+Right"], lambda: cr.goto_neighbor(1))
    act(c, "Esporta i frame confermati per l'addestramento…", ["Ctrl+Shift+T"], lambda: _export_training(win))
    act(c, "Annulla", ["Ctrl+Z"], history(lambda: win.discs.undo(), cr.undo, lambda: win.reps.undo()))
    act(c, "Ripeti", ["Ctrl+Y", "Ctrl+Shift+Z"], history(lambda: win.discs.redo(), cr.redo, lambda: win.reps.redo()))
    b = win.menuBar().addMenu("&Bilanciere")
    win.room_menus["video"].append(b)
    act(b, "Disegna i dischi sul video", ["T"], lambda: _draw_discs(win))
    act(b, "Conferma il disco e avanza di 1 frame", ["Shift+Return", "Shift+Enter"], lambda: win.discs.confirm(1))
    act(b, "Disegna con 5 punti sul bordo", ["5"], lambda: win.discs.active and win.bar_panel.discs.five.toggle())
    act(b, "Nascondi o mostra la proposta del disco", [],          # tasto X: vedi il menu Tagli
        lambda: win.discs.active and win.bar_panel.discs.hide_guess.toggle())
    act(b, "Cancella i disegni della rep…", [], lambda: win.discs.active and win.discs.clear_rep())
    act(b, "Segui il disco fino a fine rep", ["Q"], lambda: win.discs.track())
    act(b, "Disco scelto: è quello da seguire", ["F"], lambda: win.discs.editor.follow_selected())
    for name, key, dx, dy in (("a sinistra", "Left", -1, 0), ("a destra", "Right", 1, 0),
                              ("in alto", "Up", 0, -1), ("in basso", "Down", 0, 1)):
        for prefix, k in (("Alt+", 1), ("Alt+Shift+", 10)):
            act(b, f"Disco scelto: {k} px {name}", [prefix + key],
                lambda x=dx * k, y=dy * k: win.discs.nudge(x, y))
    act(b, "Esporta traiettoria in CSV", ["Ctrl+Shift+B"], win.bar.export_csv)
    act(b, "Esporta il dataset dei dischi…", [], lambda: export_disc_dataset(win))


# voci che servono solo con un video aperto, nei menu che restano visibili in Libreria
_VIDEO_FILE = ("Esporta i tagli", "Apri il clip del taglio selezionato", "Esporta video annotato…")
_ALWAYS_VIEW = ("Palette dei comandi…", "Schermo intero")


def apply_room(win, in_library: bool) -> None:
    """La barra dei menu segue la stanza: in Libreria solo ciò che ha senso lì (le voci del video sono nascoste
    e spente, così nemmeno le loro scorciatoie scattano)."""
    for menu in win.room_menus["video"]:
        menu.menuAction().setVisible(not in_library)
        for a in menu.actions():
            a.setEnabled(not in_library)
    for a in win.room_menus["file"].actions():
        if a.text() in _VIDEO_FILE:
            a.setEnabled(not in_library)
        elif a.text() == "Torna al video":
            a.setEnabled(in_library and bool(win.working))
    for a in win.room_menus["view"].actions():
        a.setEnabled(not in_library or a.text() in _ALWAYS_VIEW)


def _draw_discs(win) -> None:
    if not win.discs.active:
        win.show_panel(win.bar_panel)
    win.discs.toggle()


def _export_training(win) -> None:
    """Chiede la cartella e fa esportare i frame confermati (COCO + immagini)."""
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QFileDialog
    cfg = QSettings("Kinemetra", "Kinemetra")
    folder = QFileDialog.getExistingDirectory(win, "Cartella per i dati di addestramento",
                                              str(cfg.value("training_dir", "")))
    if folder:
        cfg.setValue("training_dir", folder)
        win.correct.export_training(folder)


def duel_choices(win, choice):
    """I video del catalogo da proporre nel Confronto, i piu' recenti per primi."""
    from kinemetra.ui.library_filters import status_of

    cat = catalog_flow.saved()
    if cat is None:
        return []
    entries = sorted(cat.entries(), key=lambda e: (e.day_text if e.day else "", e.athlete), reverse=True)
    return [choice(str(e.video_path), f"{e.athlete} · {e.label()}", status_of(e)[0], e.folder,
                   UNCATEGORIZED if is_uncategorized(e.athlete) else e.athlete, e.lift, e.day, e.load_kg,
                   _rep_count(e.folder)) for e in entries]


def _rep_count(folder) -> int:
    """Ripetizioni segnate nel video dell'alzata (0 se non ce ne sono o il file non si legge)."""
    try:
        path = next(iter(sorted(folder.glob("*.reps.json"))), None)
        return 0 if path is None else len(json.loads(path.read_text(encoding="utf-8"))["reps"])
    except (OSError, ValueError, KeyError, TypeError):
        return 0
