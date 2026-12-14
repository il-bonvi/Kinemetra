# STATO — Kinemetra

Aggiornato: 14/12/2026 · Tappa: M1 completa + UI, confronto, bilanciere, export (prossime: qualità dei punti, rilevatore, M2)

## Fatto
- M1: `ingest`, `track`, `pose` (RTMPose Halpe26, cache `.npz`+`.json` v1), `process`, `angles`, `analyze`. Provato su un video reale (power clean, da destra). Processing: buchi <=0,2 s, Butterworth 6 Hz, lato vicino.
- UI `kinemetra ui [video]`: tagli (I/O, export esatto al frame) e scheda Analisi (scelta atleta col clic, tracking+posa, scheletro, angoli sul video, grafico, tabella min/max, preset, CSV). Flusso in `workflow.py`. Da provare con modelli e alzate reali (i test usano dati sintetici).
- Confronto (Ctrl+K, `compare.py` + `ui/compare_window.py`): due alzate, intervallo I/O e punti chiave manuali (K) o automatici da min/max di un angolo; allineamento per punti chiave, lineare o tempo reale; angolo, velocità angolare, velocità normalizzata; metriche e CSV.
- Bilanciere (scheda in `kinemetra ui`, Ctrl+B / B): rilevamento (provvisorio: cerchi di Hough, dietro `ObjectBackend`), clic sull'oggetto, scala dal diametro (450 mm) o da due punti, traiettoria sul video, grafico h e v, metriche, CSV. Test sintetici; da provare su video veri.
- Export video annotato (Ctrl+Maiusc+V, `export/annotated.py`): sul video, solo scheletro su nero o affiancato; scheletro (entrambi, solo dx o solo sx, anche in app), angoli e traiettoria come nella vista; intervallo I/O, altezza max, rallentatore (0,5x-0,1x). Vista in app: video, solo scheletro o affiancati (V); velocità 0,05x-8x. Senza grafico degli angoli. Riproduzione: lettura in thread e frame ridotti alla finestra.

## Da fare
- Qualità dei punti: caviglia molto instabile (servono video reali e cache). Bilanciere: rilevatore addestrato con licenza libera (dischi, bilancieri, manubri, altri) al posto di Hough; comando CLI.
- M2: bake-off su 20-30 clip (ground truth Kinovea), modello e taglio del filtro.
- Rimandati: editor preset, valgismo frontale, margine dal bordo regolabile, grafico nel video esportato.

## Decisioni prese
- Python 3.12, Windows; UI PySide6; camera singola; angoli 2D; preset YAML; scipy di base; motore proprio con `rtmlib`.
- Angoli interni di default (180° = estensione); clinici con `--clinical` / casella. Caviglia = tibia vs asse tallone→punta (`type: lines`).
- Tagli: ricodifica x264 esatta al frame, clip `<base>_tNN.kinemetra.mp4`; i `.kinemetra.mp4` non si riconvertono.
- Confronto: sia punti chiave manuali sia automatici; ogni fase dura la media delle due alzate. Bilanciere: modello rilevatore addestrato (decisione 14/12); architettura e licenza da definire.

## Decisioni aperte
- Modello di default e taglio del filtro (M2) · GPU e telefono/fps · architettura e licenza del rilevatore attrezzi.
- ffmpeg: build LGPL (sez. 11) senza libx264; l'ingest usa libx264 (build GPL esterna).
