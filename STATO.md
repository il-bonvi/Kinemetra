# STATO — Kinemetra

Aggiornato: 13/12/2026 · Tappa corrente: M1 in corso (ingest, tracking, posa e cache fatti)

App desktop (PySide6 + pyqtgraph): articolazioni da video, angoli 2D per le alzate. Motore a CLI, pose dietro `PoseBackend`.

## Fatto
- M0: pyproject (src/, extra pose/ui/dev), scheletro pacchetto, CLI, smoke test, .gitignore completo.
- M1 / ingest: `kinemetra probe` e `kinemetra ingest` (VFR con fps nominale standard, rotazione, H.264 CFR, GOP 8; output `<video>.kinemetra.mp4`).
- M1 / tracking: `kinemetra track` (click o `--click X,Y`, YOLOX, associazione IoU con predizione, `.track.json`, `--debug`). Provato su video reale: ok.
- M1 / posa: `kinemetra pose` (PoseBackend, RTMPose Halpe26, scheletro canonico 19 punti, cache `.npz`+`.json` v1). Da provare sul PC.

## Da fare in M1 (un compito per volta)
- filtro/gap · angoli da preset (+ file YAML) · comando unico che unisce le fasi.

## Decisioni prese
- Motore Python; UI PySide6 + pyqtgraph; camera singola; angoli 2D; preset YAML. v1 senza report, archivio, tempo reale, 3D, velocità.
- Windows; venv Python 3.12 (`requires-python >=3.12`).
- Angoli: convenzione clinica (0° = estensione) con interruttore angolo interno.
- Motore proprio dietro `PoseBackend` con `rtmlib` (Sports2D solo come riferimento).
- Cache: `.npz` `[frame, punto, (x, y, conf)]` + JSON metadati accanto, con versione del formato.
- M1 prosegue in questa chat (deroga alla regola una-tappa-per-chat).

## Decisioni aperte
- Modello di default (bake-off M2) · GPU e telefono/fps.
- ffmpeg: la build LGPL (sez. 11) non ha libx264; l'ingest usa libx264 (serve build GPL, eseguibile esterno).
