# Mappa della repo — Kinemetra

Radice: `STATO.md` (tappa), `README.md` (avvio), `pyproject.toml` (extra pose/ui/dev, entry point `kinemetra`), `.gitignore`, `.gitattributes`, `LICENSE`.

## Codice — `src/kinemetra/`
- `cli.py` parser e dispatch; `cli_commands.py` probe, ingest, track, pose, process; `cli_angles.py` angles; `cli_analyze.py` analyze (tutto in uno, salta i passi già fatti).
- `ingest/`: `probe()` (metadati, rotazione, VFR), `ingest()` (H.264 CFR, GOP corto), `ffmpeg.py` (ricerca ffmpeg: env KINEMETRA_FFMPEG, PATH), `iter_frames()`/`read_frame()` in `frames.py`.
- `tracking/`: `track_athlete()` e `Track` in `tracker.py`, `PersonDetector`/`RtmlibDetector` (YOLOX) in `detector.py`, `select_at_click()` in `boxes.py`, click e video di controllo in `debug.py`.
- `pose/`: `PoseBackend` (Protocol, `base.py`), `RtmposeBackend` (rtmlib, Halpe26), `estimate_video()` in `run.py`, scheletro canonico a 19 punti in `skeleton.py`, video di controllo in `debug.py`.
- `io/cache.py`: cache `.npz` + `.json` v1 (`save_cache`, `load_cache`, `CacheMeta`).
- `processing/`: `process()` e `Processed` in `pipeline.py`; `gaps.py` (buchi brevi), `filters.py` (Butterworth fase zero), `sides.py` (lato vicino, direzione).
- `angles/`: `compute_angles()` e `AngleResult` in `compute.py`, geometria e segni in `geometry.py`, `load_preset()` e validazione in `preset.py`.
- `presets/*.yaml`: squat, deadlift, lunge, power_clean, olympic.
- Segnaposto (solo docstring): `export/` (M4), `ui/` (M3), `presets/__init__.py`, `pose/mediapipe.py`.

## Test — `tests/<modulo>/`
`angles` (geometria, preset, CLI angles/analyze), `ingest` (clip sintetiche in `conftest.py`), `io`, `pose`, `processing`, `tracking`; `test_smoke.py` (import e CLI).

## Comandi
- Installazione: `pip install -e ".[dev,pose]"`
- Uso: `kinemetra --help`
- Test di un modulo: `pytest tests/<modulo>`
- Suite completa (solo a fine tappa): `pytest`

Da non aprire: lockfile, .venv, modelli, video, *.npz, output/, tests/data/, changelogs/.
