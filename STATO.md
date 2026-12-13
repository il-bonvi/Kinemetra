# STATO — Kinemetra

Aggiornato: 13/12/2026 · Tappa corrente: M0 completata (prossima: M1)

## Cos'è
App desktop (Python, PySide6 + pyqtgraph) che rileva le articolazioni da video e calcola angoli 2D per analizzare le alzate. Motore indipendente dall'interfaccia (CLI), pose model dietro `PoseBackend`.

## Fatto
- M0: pyproject (layout `src/`, extra pose/ui/dev), scheletro del pacchetto, CLI vuota (`--help`, `--version`), smoke test.

## Decisioni prese
- Motore Python; UI PySide6 + pyqtgraph; camera singola; angoli 2D; preset YAML per esercizio.
- v1 senza report, archivio atleti, tempo reale, 3D, velocità.
- Computer di lavoro: Windows. Python del venv: 3.12 (`requires-python >=3.12`, richiesto da numpy/scipy/av recenti).

## Decisioni aperte
- Convenzione angoli di default · modello di default (bake-off M2) · Sports2D come base o motore proprio · GPU e telefono/fps · formato cache.
- Da chiudere prima di M1, in ordine: convenzione angoli, Sports2D, formato cache.

## Regole fisse
- Vedi istruzioni di progetto (lettura mirata, una tappa per chat, consegna cumulativa).
