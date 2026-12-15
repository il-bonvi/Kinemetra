# STATO — Kinemetra
Aggiornato: 15/12/2026 · Tappa: M1 completa + UI, confronto, bilanciere, export (prossime: qualità dei punti, rilevatore, M2)
## Fatto
- M1: `ingest`, `track`, `pose` (RTMPose Halpe26, cache `.npz`+`.json` v1), `process`, `angles`, `analyze`. Provato su un video reale (power clean, da destra). Processing: buchi <=0,2 s, Butterworth 6 Hz, lato vicino.
- UI `kinemetra ui [video]`: tagli (I/O, export esatto al frame) e scheda Analisi (scelta atleta col clic, tracking+posa, scheletro, angoli sul video, grafico, tabella min/max, preset, CSV). Flusso in `workflow.py`. Da provare con modelli e alzate reali (i test usano dati sintetici).
- Confronto (Ctrl+K, `compare.py` + `ui/compare_window.py`): due alzate, intervallo I/O e punti chiave manuali (K) o automatici da min/max di un angolo; allineamento per punti chiave, lineare o tempo reale; angolo, velocità angolare, velocità normalizzata; metriche e CSV.
- Bilanciere (scheda in `kinemetra ui`, Ctrl+B / B): rilevamento (provvisorio: cerchi di Hough, dietro `ObjectBackend`), clic sull'oggetto, scala dal diametro (450 mm) o da due punti, traiettoria sul video, grafico h e v, metriche, CSV. Seguimento robusto (taglia, salto massimo, fuori-valori), nascondi/cancella. Su video reale Hough sbaglia: serve di meglio.
- Aspetto (scheda): lato, parti (testa, busto, braccia, avambracci, gambe, piedi), punti incerti, colori, spessori, angoli (dimensione, fondo); vale in app e nell'export (Ctrl+Maiusc+V: vista, scheletro, angoli, traiettoria come in app; I/O, altezza, rallentatore). Vista video / scheletro / affiancati (V), velocità 0,05x-8x. Riproduzione in thread.

## Da fare (in ordine)
- [ ] Angoli del lato opposto alla camera, opzionali (utili nello jerk).
- [ ] Angolo sempre dallo stesso lato: in estensione massima deve poter superare 180°, senza ribaltarsi.
- [ ] Atleta fuori dal video: poter riprendere il tracking (ora analizza a vuoto).
- [ ] Scheletro tratteggiato con vista perfetta (clean "J"): capire il motivo (servono `.json`/`.npz`).
- [ ] Annotazione frame con scatole (COCO) per addestrare il rilevatore attrezzi; poi il rilevatore (licenza libera).
- [ ] Caviglia instabile (video reali e cache) · M2 bake-off (20-30 clip, Kinovea) · CLI bilanciere.
- Rimandati: editor preset, valgismo frontale, margine bordo regolabile, grafico nel video esportato.

## Decisioni prese
- Python 3.12, Windows; UI PySide6; camera singola; angoli 2D; preset YAML; scipy di base; motore proprio con `rtmlib`; tagli con ricodifica x264 esatta (`<base>_tNN.kinemetra.mp4`).
- Angoli interni di default (180° = estensione); clinici con `--clinical` / casella. Caviglia = tibia vs asse tallone→punta (`type: lines`).
- Confronto: sia punti chiave manuali sia automatici; ogni fase dura la media delle due alzate. Bilanciere: solo rilevatore addestrato, senza inseguitore classico (15/12); Hough provvisorio; architettura e licenza da definire.

## Decisioni aperte
- Modello di default e taglio del filtro (M2) · GPU e telefono/fps · architettura e licenza del rilevatore attrezzi · ffmpeg: build LGPL senza libx264 (l'ingest usa x264, build GPL esterna).
