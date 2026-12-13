# Mappa della repo — Kinemetra

Stato: M0 completa, M1 in corso (ingest e tracking fatti). Dimensioni in byte; i moduli vuoti hanno solo la docstring.

| Percorso | Byte | Contenuto |
| --- | ---: | --- |
| .gitignore | 1604 | file esclusi dalla repo |
| README.md | 497 | avvio rapido |
| STATO.md | 1605 | stato della tappa corrente |
| docs/mappa-repo.md | 2875 | questa mappa |
| pyproject.toml | 905 | metadati, dipendenze (extra: pose, ui, dev), entry point `kinemetra` |
| src/kinemetra/__init__.py | 74 | pacchetto, `__version__` |
| src/kinemetra/angles/__init__.py | 55 | vuoto, da implementare in M1 |
| src/kinemetra/cli.py | 4652 | CLI: `probe`, `ingest`, `track` |
| src/kinemetra/export/__init__.py | 44 | vuoto, da implementare in M4 |
| src/kinemetra/ingest/__init__.py | 298 | API pubblica dell'ingest |
| src/kinemetra/ingest/convert.py | 2343 | `ingest()`: conversione H.264 CFR, GOP corto |
| src/kinemetra/ingest/ffmpeg.py | 1600 | ricerca ffmpeg/ffprobe (env KINEMETRA_FFMPEG, PATH) e lancio comandi |
| src/kinemetra/ingest/frames.py | 1039 | `iter_frames()`, `read_frame()` (OpenCV) |
| src/kinemetra/ingest/probe.py | 5250 | `probe()`: metadati, rotazione, VFR, fps nominale standard, timestamp |
| src/kinemetra/io/__init__.py | 44 | vuoto, da implementare in M1 |
| src/kinemetra/pose/__init__.py | 54 | vuoto, da implementare in M1 |
| src/kinemetra/pose/base.py | 67 | vuoto, da implementare in M1 |
| src/kinemetra/pose/mediapipe.py | 54 | vuoto, da implementare in M1 |
| src/kinemetra/pose/rtmpose.py | 36 | vuoto, da implementare in M1 |
| src/kinemetra/pose/skeleton.py | 62 | vuoto, da implementare in M1 |
| src/kinemetra/presets/__init__.py | 42 | vuoto, da implementare in M1 |
| src/kinemetra/processing/__init__.py | 78 | vuoto, da implementare in M1 |
| src/kinemetra/tracking/__init__.py | 318 | API pubblica del tracking |
| src/kinemetra/tracking/boxes.py | 1998 | IoU e `select_at_click()` |
| src/kinemetra/tracking/debug.py | 2138 | click interattivo (OpenCV) e video di controllo |
| src/kinemetra/tracking/detector.py | 1420 | `PersonDetector` (Protocol) e `RtmlibDetector` (YOLOX) |
| src/kinemetra/tracking/tracker.py | 3829 | `track_athlete()`: associazione IoU con predizione, `Track` |
| src/kinemetra/ui/__init__.py | 44 | vuoto, da implementare in M3 |
| tests/ingest/conftest.py | 797 | clip sintetiche (CFR, VFR) generate con ffmpeg |
| tests/ingest/test_convert.py | 1519 | test conversione e CLI ingest/probe |
| tests/ingest/test_probe.py | 2119 | test probe, VFR, fps standard |
| tests/test_smoke.py | 1230 | smoke test: import pacchetto e CLI |
| tests/tracking/test_frames_debug.py | 1325 | test lettura frame e video di controllo |
| tests/tracking/test_tracker.py | 3513 | test tracker con rilevamenti sintetici |

Da non aprire: lockfile, .venv, modelli, video, *.npz, output/, tests/data/, changelogs/.
