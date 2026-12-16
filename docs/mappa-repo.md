# Mappa della repo — Kinemetra

Radice: `STATO.md` (tappa), `README.md` (avvio), `pyproject.toml` (extra pose/ui/dev, entry point `kinemetra`), `.gitignore`, `.gitattributes`, `LICENSE`.

## Codice — `src/kinemetra/`
- `cli.py` parser e dispatch; `compare.py` confronto di due alzate (punti chiave, allineamento, velocità, metriche, CSV; senza UI); `workflow.py` flusso senza UI (persone, tracking, posa, `Analysis`, `summarize`, CSV); `cli_commands.py` probe, ingest, track, pose, process, ui; `cli_angles.py` angles; `cli_analyze.py` analyze (tutto in uno, salta i passi già fatti).
- `ingest/`: `probe()` (metadati, rotazione, VFR), `ingest()` (H.264 CFR, GOP corto, `is_working()`), `trim.py` (`trim()` clip esatti al frame, nomi `_tNN`), `ffmpeg.py` (ricerca ffmpeg: env KINEMETRA_FFMPEG, PATH), `iter_frames()`/`read_frame()`/`FrameReader` (accesso casuale) in `frames.py`.
- `tracking/`: `track_athlete()` e `Track` in `tracker.py`, `PersonDetector`/`RtmlibDetector` (YOLOX) in `detector.py`, `select_at_click()` in `boxes.py`, click e video di controllo in `debug.py`.
- `pose/`: `PoseBackend` (Protocol, `base.py`), `RtmposeBackend` (rtmlib, Halpe26), `estimate_video()` in `run.py`, scheletro canonico a 19 punti in `skeleton.py`, video di controllo in `debug.py`.
- `barbell/`: `ObjectBackend` e `Detection` (`base.py`), `detect_video()` e `detect_file()` con cache (`run.py`, `store.py`), `HoughBackend` provvisorio (`hough.py`), `Scale` (`scale.py`), `pick()` e `build_trajectory()` (`trajectory.py`), `bar_metrics()` e CSV (`metrics.py`).
- `io/cache.py`: cache `.npz` + `.json` v1 (`save_cache`, `load_cache`, `CacheMeta`).
- `processing/`: `process()` e `Processed` in `pipeline.py`; `gaps.py` (buchi brevi), `filters.py` (Butterworth fase zero), `sides.py` (lato vicino, direzione).
- `angles/`: `compute_angles()` e `AngleResult` in `compute.py`, geometria e segni in `geometry.py`, `load_preset()` e validazione in `preset.py`.
- `presets/*.yaml`: squat, deadlift, lunge, power_clean, olympic.
- `ui/` (PySide6): `app.py` avvio e tema, `main_window.py` finestra, scorciatoie e flusso, `player.py` riproduzione, `video_view.py` frame, scheletro e riquadri, `angle_overlay.py` archi e valori degli angoli sul video, `timeline.py` barra con marcatori, `menus.py` menu e scorciatoie, `analysis_panel.py` scheda Analisi, `analysis_controller.py` scelta atleta/analisi/overlay, `graph.py` grafico angoli, `transport.py` comandi (velocità, vista), `segment_panel.py` elenco tagli, `segments.py` modello tagli (senza Qt), `compare_window.py` finestra Confronto (e `open_from_main`), `bar_panel.py` scheda Bilanciere, `bar_controller.py` flusso del bilanciere, `bar_graph.py` grafico h e v, `lift_pane.py` pannello di una alzata, `compare_plot.py` grafico A/B, `compare_table.py` metriche, `timecode.py`, `workers.py` thread per ingest/taglio.
- `export/annotated.py`: video annotato (disegna con Qt su un buffer e scrive con ffmpeg); `ui/overlay_paint.py` disegno di scheletro e traiettoria condiviso da vista ed export, `ui/overlay_style.py` aspetto (lato, parti, colori, angoli), `ui/appearance_panel.py` scheda Aspetto, `ui/errors.py` registro degli errori imprevisti, `ui/angles_box.py` gruppo Angoli (valori, arco), `ui/wheel_guard.py` rotella solo su campi selezionati, `ui/look_bar.py` stili rapidi e salvati, `ui/look_store.py` stili salvati su disco (cartella utente), `ui/color_button.py` selettore di colore, `ui/appearance_colors.py` colori di singole linee e singoli angoli, `ui/appearance_link.py` collega Aspetto alla finestra (intervalli del lato lontano, salvataggio `.look.json` per video), `ui/scroll.py` schede scorrevoli, `ui/jobs.py` esecuzione dei compiti in thread per la finestra, `ui/export_dialog.py` e `ui/annotated_export.py` opzioni e flusso, `ui/prefetch.py` lettura dei frame in un thread per la riproduzione.
- Segnaposto (solo docstring): `presets/__init__.py`, `pose/mediapipe.py`.

## Test — `tests/<modulo>/`
`barbell` (scala, traiettoria, metriche, cache, Hough), `export` (video annotato), `angles` (geometria, preset, CLI angles/analyze), `ingest` (clip sintetiche in `conftest.py`), `io`, `pose`, `processing`, `tracking`, `ui` (modello tagli, finestra e analisi offscreen con rilevatore finto); `test_workflow.py`; `test_compare.py`; `test_smoke.py` (import e CLI).

## Comandi
- Installazione: `pip install -e ".[dev,pose,ui]"`
- Uso: `kinemetra --help`; interfaccia: `kinemetra ui [video]`
- Test di un modulo: `pytest tests/<modulo>`
- Suite completa (solo a fine tappa): `pytest`

Da non aprire: lockfile, .venv, modelli, video, *.npz, output/, tests/data/, changelogs/.
