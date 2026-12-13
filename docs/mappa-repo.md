# Mappa della repo — Kinemetra

Stato: M0 completata. File reali, dimensioni in byte. I moduli sono vuoti (una riga di docstring) fino alla tappa indicata.

| Percorso | Byte | Contenuto |
| --- | ---: | --- |
| .gitignore | 1604 | file esclusi dalla repo |
| README.md | 497 | avvio rapido |
| STATO.md | 1095 | stato della tappa corrente |
| docs/mappa-repo.md | 1806 | questa mappa |
| pyproject.toml | 905 | metadati, dipendenze (extra: pose, ui, dev), entry point `kinemetra` |
| src/kinemetra/__init__.py | 74 | pacchetto, `__version__` |
| src/kinemetra/angles/__init__.py | 55 | docstring vuota, da implementare in M1 |
| src/kinemetra/cli.py | 698 | CLI (`--help`, `--version`) |
| src/kinemetra/export/__init__.py | 44 | docstring vuota, da implementare in M4 |
| src/kinemetra/ingest/__init__.py | 69 | docstring vuota, da implementare in M1 |
| src/kinemetra/io/__init__.py | 44 | docstring vuota, da implementare in M1 |
| src/kinemetra/pose/__init__.py | 54 | docstring vuota, da implementare in M1 |
| src/kinemetra/pose/base.py | 67 | docstring, da implementare in M1 |
| src/kinemetra/pose/mediapipe.py | 54 | docstring, da implementare in M1 |
| src/kinemetra/pose/rtmpose.py | 36 | docstring, da implementare in M1 |
| src/kinemetra/pose/skeleton.py | 62 | docstring, da implementare in M1 |
| src/kinemetra/presets/__init__.py | 42 | docstring vuota, da implementare in M1 |
| src/kinemetra/processing/__init__.py | 78 | docstring vuota, da implementare in M1 |
| src/kinemetra/tracking/__init__.py | 45 | docstring vuota, da implementare in M1 |
| src/kinemetra/ui/__init__.py | 44 | docstring vuota, da implementare in M3 |
| tests/test_smoke.py | 1230 | smoke test: import pacchetto e CLI |

Da non aprire: lockfile, .venv, modelli, video, *.npz, output/, tests/data/, changelogs/.
