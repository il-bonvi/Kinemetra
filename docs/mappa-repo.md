# Mappa della repo — Kinemetra

Radice: `STATO.md` (tappa), `README.md` (avvio), `pyproject.toml` (extra pose/ui/dev, entry point `kinemetra`), `.gitignore`, `.gitattributes`, `LICENSE`.

## Codice — `src/kinemetra/`
- `cli.py` parser e dispatch; `compare.py` confronto di due alzate (punti chiave, allineamento, velocità, metriche, CSV; senza UI); `workflow.py` flusso senza UI (persone, tracking, posa, `Analysis`, `summarize`, CSV); `cli_commands.py` probe, ingest, track, pose, process, ui; `cli_angles.py` angles; `cli_analyze.py` analyze (tutto in uno, salta i passi già fatti).
- `ingest/`: `probe()` (metadati, rotazione, VFR), `ingest()` (H.264 CFR, GOP corto, `is_working()`), `trim.py` (`trim()` clip esatti al frame, nomi `_tNN`), `ffmpeg.py` (ricerca ffmpeg: env KINEMETRA_FFMPEG, PATH), `iter_frames()`/`read_frame()`/`FrameReader` (accesso casuale) in `frames.py`.
- `tracking/`: `track_athlete()` e `Track` in `tracker.py`, `PersonDetector`/`RtmlibDetector` (YOLOX) in `detector.py`, `select_at_click()` in `boxes.py`, click e video di controllo in `debug.py`.
- `pose/`: `PoseBackend` (Protocol, `base.py`), `RtmposeBackend` (rtmlib, Halpe26), `estimate_video()` in `run.py`, scheletro canonico a 19 punti in `skeleton.py`, video di controllo in `debug.py`.
- `barbell/`: `ObjectBackend` e `Detection` (`base.py`), `detect_video()` (`run.py`), `Scale` e scale da disco o da due punti (`scale.py`), `build_trajectory()` che segue l'oggetto cliccato (`trajectory.py`), `bar_metrics()` e CSV (`metrics.py`); nessun modello ancora.
- `io/cache.py`: cache `.npz` + `.json` v1 (`save_cache`, `load_cache`, `CacheMeta`).
- `processing/`: `process()` e `Processed` in `pipeline.py`; `gaps.py` (buchi brevi), `filters.py` (Butterworth fase zero), `sides.py` (lato vicino, direzione).
- `angles/`: `compute_angles()` e `AngleResult` in `compute.py`, geometria e segni in `geometry.py`, `load_preset()` e validazione in `preset.py`.
- `presets/*.yaml`: squat, deadlift, lunge, power_clean, olympic.
- `ui/` (PySide6): `app.py` avvio e tema, `main_window.py` finestra, scorciatoie e flusso, `player.py` riproduzione, `video_view.py` frame, scheletro e riquadri, `angle_overlay.py` archi e valori degli angoli sul video, `timeline.py` barra con marcatori, `menus.py` menu e scorciatoie, `analysis_panel.py` scheda Analisi, `analysis_controller.py` scelta atleta/analisi/overlay, `graph.py` grafico angoli, `transport.py` comandi, `segment_panel.py` elenco tagli, `segments.py` modello tagli (senza Qt), `compare_window.py` finestra Confronto, `lift_pane.py` pannello di una alzata, `compare_plot.py` grafico A/B, `compare_table.py` metriche, `timecode.py`, `workers.py` thread per ingest/taglio.
- Segnaposto (solo docstring): `export/` (M4), `presets/__init__.py`, `pose/mediapipe.py`.

## Test — `tests/<modulo>/`
`barbell` (scala, traiettoria, metriche con rilevatore finto), `angles` (geometria, preset, CLI angles/analyze), `ingest` (clip sintetiche in `conftest.py`), `io`, `pose`, `processing`, `tracking`, `ui` (modello tagli, finestra e analisi offscreen con rilevatore finto); `test_workflow.py`; `test_compare.py`; `test_smoke.py` (import e CLI).

## Comandi
- Installazione: `pip install -e ".[dev,pose,ui]"`
- Uso: `kinemetra --help`; interfaccia: `kinemetra ui [video]`
- Test di un modulo: `pytest tests/<modulo>`
- Suite completa (solo a fine tappa): `pytest`

Da non aprire: lockfile, .venv, modelli, video, *.npz, output/, tests/data/, changelogs/.
