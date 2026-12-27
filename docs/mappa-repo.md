# Mappa della repo — Kinemetra

Radice: `STATO.md`, `README.md`, `pyproject.toml` (entry point `kinemetra`), `.gitignore`, `.gitattributes`, `LICENSE`.
`docs/`: `mappa-repo.md` questa mappa · `addestramento-dischi.md` guida al venv di addestramento

## `src/kinemetra/`
- `cli.py` parser e dispatch · `cli_commands.py` probe, ingest, track, pose, process, ui · `cli_angles.py` angles · `cli_analyze.py` analyze · `cli_train.py` train-discs
- `workflow.py` flusso senza UI (`Analysis`, `summarize`, CSV) · `analysis_run.py` tracking e posa in un solo passaggio · `compare.py` confronto, senza UI · `superpose.py` scheletri di due alzate nello stesso tempo e spazio, senza UI · `series.py` tutte le rep di una serie su 0–100 % (media e dispersione), senza UI · `turns.py` punti di inversione dell'altezza di un'articolazione, senza UI · `reps.py` ripetizioni e `<video>.reps.json`, senza UI · `device.py` GPU/CPU dei modelli
- `ingest/`: `probe.py` metadati, rotazione, VFR · `convert.py` ingest H.264 CFR · `trim.py` clip esatti · `ffmpeg.py` ricerca ffmpeg · `frames.py` lettura frame
- `tracking/`: `tracker.py` `track_athlete` · `detector.py` YOLOX persone · `boxes.py` scelta col clic · `debug.py` video di controllo
- `pose/`: `base.py` `PoseBackend` · `rtmpose.py` backend rtmlib Halpe26 · `run.py` `estimate_video` · `skeleton.py` scheletro 19 punti · `debug.py` video di controllo · `mediapipe.py` segnaposto
- `barbell/`: `base.py` `ObjectBackend` · `run.py` rilevamento video e `store.py` cache (per il modello futuro, non usati dall'interfaccia) · `scale.py` scala mm · `trajectory.py` traiettoria · `shapes.py` disco disegnato (ellisse) · `disc_follow.py` segue il disco disegnato (aiuto all'annotazione) · `annotations.py` dischi per frame, `<video>.discs.json`, interpolazione · `metrics.py` metriche, CSV
- `io/cache.py`: cache `.npz` + `.json` v1
- `corrections/`: `store.py` `Corrections` (spostamenti, «nascosto», conferma frame, annulla/ripeti, variazioni) · `bulk.py` modifiche su più frame (interpolazione, stesso punto su intervallo, conferma in blocco) · `flags.py` segni dei punti · `persist.py` `<video>.corr.json`
- `catalog/`: `entry.py` `LiftEntry` + `lift.json`, `Uncategorized` · `store.py` `Catalog` (scansione libera, alzate, atleti, tipi; modifica = sposta la cartella; `entry_of`, `reorder`, `merge_legacy`) · `placement.py` posizione vs dati
- `training/coco.py`: export dei frame confermati in COCO keypoints (immagini + json) · `discs_coco.py` dataset COCO dei dischi disegnati · `discs_train.py` addestra RF-DETR Nano ed esporta ONNX (extra `train`)
- `processing/`: `pipeline.py` `process` · `gaps.py` buchi · `filters.py` Butterworth · `sides.py` lato vicino
- `angles/`: `compute.py` `compute_angles` · `geometry.py` geometria, segni · `preset.py` caricamento preset
- `presets/`: squat, deadlift, lunge, power_clean, olympic (`*.yaml`); `__init__.py` segnaposto
- `export/annotated.py`: video annotato (Qt + ffmpeg)

### `ui/` 
- Tema e kit: `theme/` (`tokens.py` token scuri/chiari, `qss.py` unico stylesheet, `motion.py` durate e movimento ridotto, `__init__.py` `apply`, palette) · `kit/` (`button.py`, `chip.py`, `field.py` etichetta flottante, `flow.py` righe a capo, `panel.py`, `picker.py` scelta/«+ Crea», `section.py` sezione animata)
- Finestra e riproduzione: `app.py` avvio, tema · `main_window.py` finestra con le due stanze, tasto Home, flusso · `fade_stack.py` pila con dissolvenza · `editor_view.py` editor (barra, rail, centro, pannello) · `editor_top.py` barra in alto (contesto, avanzamento, palette, azione consigliata) · `progress_strip.py` striscia di avanzamento e passo suggerito · `command_palette.py` palette Ctrl+P · `turn_marks.py` inversioni su video e grafico · `quick_view.py` interruttori rapidi sul video (temporanei) · `video_overlays.py` HUD e barra flottante sul video · `fit.py` pannelli che si restringono invece di tagliarsi · `cursor_plot.py` grafico in cache, a ogni frame si ridisegna solo il cursore · `graph_legend.py` pulsanti per accendere gli angoli (grafico e Aspetto) · `spark_delegate.py` curva nella cella della tabella · `kit/empty.py` liste e tabelle con testo guida da vuote · `icons.py` icone vettoriali (rail, trasporto) · `tool_rail.py` rail di strumenti · `side_panel.py` pannello laterale animato e ridimensionabile · `menus.py` menu, scorciatoie · `player.py` · `prefetch.py` frame in thread · `video_view.py` video, overlay, zoom/pan · `zoom.py` geometria dello zoom · `point_edit.py` trascinamento dei punti · `correct_panel.py` scheda Correggi · `correct_controller.py` correzioni ↔ vista e analisi · `analysis_labels.py` etichette e colori degli angoli · `timeline.py` · `transport.py` · `speeds.py`, `speed_combo.py` velocità scelte/scritte, uguali in app ed export · `segments.py` modello tagli · `segment_panel.py` elenco tagli · `timecode.py` · `scroll.py` · `workers.py`, `jobs.py` thread · `eta.py` tempo stimato alla fine · `errors.py` log errori · `wheel_guard.py` rotella
- Ripetizioni: `rep_bar.py` barra sopra la timeline · `rep_controller.py` segna, salta, ripeti, salva
- Analisi: `analysis_panel.py` scheda · `analysis_controller.py` flusso · `graph.py` grafico angoli · `angle_overlay.py` archi sul video · `angles_box.py` gruppo Angoli
- Bilanciere: `bar_panel.py` scheda · `bar_controller.py` flusso · `bar_graph.py` grafico h, v · `disc_editor.py` disegno dei dischi sul video · `disc_section.py` comandi nella scheda · `disc_controller.py` editor ↔ archivio e traiettoria · `gray_reader.py` frame in grigio per l'inseguimento · `disc_export.py` menu dell'export del dataset · `bar_overlay.py` traiettoria e disco da mostrare, disegno condiviso
- Stanza Confronto: `duel_room.py` schermata · `duel_header.py` testata e opzioni · `duel_draw.py` disegno del frame · `duel_bar.py` traiettoria del bilanciere nel confronto · `duel_slot.py` lato A/B (video, rep) · `duel_picker.py` scelta del video (filtri, gruppi) · `duel_skeleton.py` stile degli scheletri e menu · `duel_look.py` segmenti nascosti nel `.look.json` · `duel_look_menu.py` voci dei menu · `duel_canvas.py` scheletri sovrapposti · `duel_trails.py` menu delle scie nel Confronto · `duel_series.py` vista Serie · `duel_graphs.py` scelta angoli, grafici e goniometri · `duel_metrics.py` tabella metriche e CSV · `duel_keys.py` punti chiave automatici · `duel_slider.py` barra con i punti chiave · `duel_scale.py` scala di B · `key_names.py` nomi dei punti chiave · `duel_clock.py` riproduzione comune · `duel_loader.py` caricamento e frame
- Confronto dettagliato: `compare_window.py` finestra · `lift_pane.py` pannello alzata · `compare_plot.py` · `compare_table.py`
- Aspetto: `hit_test.py` punto/linea sotto il clic · `bar_box.py` gruppo Bilanciere (cosa mostrare e stile) · `element_edits.py` ritocchi per elemento · `element_popup.py` finestrella del ritocco · `hidden_list.py` elenco nascosti con «Mostra» · `appearance_panel.py` scheda a sezioni, «Esporta» fisso · `appearance_style.py` controlli ↔ `OverlayStyle` · `appearance_colors.py` colori singoli · `appearance_link.py` lega a finestra, `.look.json` · `look_bar.py` stili rapidi · `look_store.py` stili salvati · `color_button.py` campione · `color_picker.py` popup colori (campioni, recenti, hex, spettro) · `overlay_style.py` stile · `overlay_paint.py` disegno condiviso · `trail_paint.py` scie (punti e disegno condiviso) · `trail_box.py` gruppo Scie
- Libreria: `library_parts.py` avvisi, stati vuoti, cartelle illeggibili · `library_view.py` stanza (atleti, chip, stati vuoti) · `library_grid.py` griglia e selezione · `library_card.py` scheda · `catalog_settings.py` Impostazioni → Catalogo (cartella, tipi, unione) · `library_drag.py` trascinare schede sull'atleta · `library_filters.py` filtri, conteggi · `library_actions.py` menu e azioni sulle alzate · `library_watch.py` rileva cambi alla radice · `thumbs.py` miniature in thread
- Importazione: `import_bar.py` barra non modale (importa, modifica, sposta) · `import_row.py` riga · `catalog_flow.py` radice, `request` (gate), `install` · `catalog_lifts.py` elenco dei tipi di alzata
- Export: `export_dialog.py` opzioni · `annotated_export.py` flusso

## Test — `tests/<modulo>/`
`angles`, `barbell`, `catalog`, `corrections`, `export`, `ingest`, `io`, `pose`, `processing`, `tracking`, `training`, `ui`; `test_workflow/compare/reps/series/superpose/turns/smoke.py`.

## Comandi
- Installazione: `pip install -e ".[dev,pose,ui]"`
- Uso: `kinemetra --help`; interfaccia: `kinemetra ui [video]`
- Test di un modulo: `pytest tests/<modulo>`
- Suite completa (solo a fine tappa): `pytest`

Da non aprire: lockfile, .venv, modelli, video, *.npz, output/, tests/data/, changelogs/.
