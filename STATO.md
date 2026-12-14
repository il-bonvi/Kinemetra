# STATO — Kinemetra

Aggiornato: 13/12/2026 · Tappa corrente: M1 completa + UI anticipata (prossima: M2, validazione)

App desktop (PySide6 + pyqtgraph): articolazioni da video, angoli 2D per le alzate. Motore a CLI, pose dietro `PoseBackend`.

## Fatto
- M0 scheletro; M1: `ingest`, `track`, `pose` (RTMPose Halpe26, cache `.npz`+`.json` v1), `process`, `angles --preset`, `analyze` (tutto in uno). Provato su un video reale (power clean, ripresa da destra): angoli plausibili.
- UI (`kinemetra ui [video]`): tagli (player, marcatori I/O, export esatto al frame) e scheda Analisi (scelta atleta col clic, tracking+posa con barra %, scheletro, valori e archi degli angoli sul video con spunte per angolo, grafico, tabella min/max con salto al frame, preset, CSV). Flusso in `workflow.py`. Da provare con modelli reali: i test usano rilevatore/posa finti.
- Processing: buchi <=0,2 s, Butterworth 6 Hz fase zero; lato vicino e direzione rilevati; frame con riquadro stimato/al bordo e punti fuori campo = non affidabili.

## Da fare
- M2: bake-off su 20-30 clip proprie (ground truth Kinovea), scelta del modello e del taglio del filtro.
- Rimandati: editor dei preset nell'interfaccia (per scelta), valgismo frontale (angolo senza segno 2D), margine dal bordo regolabile, `--side` fisso per ogni clip.

## Decisioni prese
- Motore Python; UI PySide6 + pyqtgraph; camera singola; angoli 2D; preset YAML. v1 senza report, archivio, tempo reale, 3D, velocità.
- Windows; venv Python 3.12 (`requires-python >=3.12`); scipy dipendenza di base.
- Angoli interni di default (180° = estensione); clinici (0° = estensione) con `--clinical` / casella nel pannello; segni in `angles/geometry.py`. Caviglia = tibia vs asse tallone→punta (`type: lines`), non la sez. 6.
- Tagli: ricodifica x264 come l'ingest (esatti al frame), clip `<base>_tNN.kinemetra.mp4` accanto al video; i `.kinemetra.mp4` non si riconvertono.
- Motore proprio dietro `PoseBackend` con `rtmlib`; cache `.npz` + JSON con versione.

## Decisioni aperte
- Modello di default e taglio del filtro (M2) · GPU e telefono/fps.
- ffmpeg: build LGPL (sez. 11) senza libx264; l'ingest usa libx264 (build GPL esterna).
