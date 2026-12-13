# STATO — Kinemetra

Aggiornato: 13/12/2026 · Tappa corrente: M1 in corso (compito 1 di M1: ingest, fatto)

App desktop (PySide6 + pyqtgraph): articolazioni da video, angoli 2D per le alzate. Motore a CLI, pose dietro `PoseBackend`.

## Fatto
- M0: pyproject (src/, extra pose/ui/dev), scheletro pacchetto, CLI, smoke test, .gitignore completo.
- M1 / ingest: `kinemetra probe` e `kinemetra ingest` (ffprobe, rilevamento VFR con fps nominale agganciato a valori standard, rotazione, conversione H.264 CFR ai fps originali, GOP 8, senza B-frame, senza audio; output `<video>.kinemetra.mp4`, riusato se aggiornato).

## Da fare in M1 (un compito per volta)
- Selezione/tracking atleta · PoseBackend + RTMPose · scheletro canonico · filtro/gap · angoli da preset · cache.

## Decisioni prese
- Motore Python; UI PySide6 + pyqtgraph; camera singola; angoli 2D; preset YAML per esercizio.
- v1 senza report, archivio atleti, tempo reale, 3D, velocità.
- Windows; venv Python 3.12 (`requires-python >=3.12`).
- Angoli: convenzione clinica (0° = estensione) con interruttore angolo interno.
- Motore proprio dietro `PoseBackend` con `rtmlib` (Sports2D solo come riferimento).
- Cache: `.npz` `[frame, punto, (x, y, conf)]` + JSON metadati accanto, con versione del formato.
- M1 prosegue in questa chat (deroga alla regola una-tappa-per-chat).

## Decisioni aperte
- Modello di default (bake-off M2) · GPU e telefono/fps.
- ffmpeg: la build LGPL (sez. 11) non ha libx264; l'ingest usa libx264 (serve build GPL, eseguibile esterno).
