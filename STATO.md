# STATO — Kinemetra

Aggiornato: 14/12/2026 · Tappa: M1 completa + UI e confronto (prossime: qualità dei punti, bilanciere, M2)

## Fatto
- M1: `ingest`, `track`, `pose` (RTMPose Halpe26, cache `.npz`+`.json` v1), `process`, `angles`, `analyze`. Provato su un video reale (power clean, da destra). Processing: buchi <=0,2 s, Butterworth 6 Hz, lato vicino.
- UI `kinemetra ui [video]`: tagli (I/O, export esatto al frame) e scheda Analisi (scelta atleta col clic, tracking+posa, scheletro, angoli sul video, grafico, tabella min/max, preset, CSV). Flusso in `workflow.py`. Da provare con modelli e alzate reali (i test usano dati sintetici).
- Confronto (Ctrl+K, `compare.py` + `ui/compare_window.py`): due alzate, intervallo I/O e punti chiave manuali (K) o automatici da min/max di un angolo; allineamento per punti chiave, lineare o tempo reale; angolo, velocità angolare, velocità normalizzata; metriche e CSV.
- Bilanciere (`barbell/`, senza UI né modello): `ObjectBackend`, scala (disco 450 mm, due punti su lunghezza nota), traiettoria seguita dal clic, metriche (escursione, tempo e velocità di salita, picchi). Test sintetici.

## Da fare
- Qualità dei punti: angolo della caviglia molto instabile (servono video reali e cache per misurare l'oscillazione).
- Bilanciere: rilevatore con licenza libera (dischi, bilancieri, manubri, altri), poi interfaccia e CLI.
- M2: bake-off su 20-30 clip (ground truth Kinovea), modello e taglio del filtro.
- Rimandati: editor preset, valgismo frontale, margine dal bordo regolabile.

## Decisioni prese
- Python 3.12, Windows; UI PySide6; camera singola; angoli 2D; preset YAML; scipy di base; motore proprio con `rtmlib`.
- Angoli interni di default (180° = estensione); clinici con `--clinical` / casella. Caviglia = tibia vs asse tallone→punta (`type: lines`).
- Tagli: ricodifica x264 esatta al frame, clip `<base>_tNN.kinemetra.mp4`; i `.kinemetra.mp4` non si riconvertono.
- Confronto: sia punti chiave manuali sia automatici; ogni fase dura la media delle due alzate. Bilanciere: modello rilevatore addestrato (decisione 14/12); architettura e licenza da definire.

## Decisioni aperte
- Modello di default e taglio del filtro (M2) · GPU e telefono/fps. · architettura e licenza del rilevatore attrezzi.
- ffmpeg: build LGPL (sez. 11) senza libx264; l'ingest usa libx264 (build GPL esterna).
