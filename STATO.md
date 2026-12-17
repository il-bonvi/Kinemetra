# STATO — Kinemetra
Aggiornato: 16/12/2026 · Tappa: M1 completa + UI, confronto, bilanciere, export (prossime: qualità dei punti, rilevatore, M2)
## Fatto
- M1: `ingest`, `track`, `pose` (RTMPose Halpe26, cache `.npz`+`.json` v1), `process` (buchi <=0,2 s, Butterworth 6 Hz, lato vicino), `angles`, `analyze`. Provato su un video reale (power clean, da destra).
- UI `kinemetra ui [video]`: tagli esatti al frame e scheda Analisi (atleta col clic, posa, angoli sul video, grafico, min/max, preset, CSV). Test solo su dati sintetici; da provare con alzate reali.
- Confronto (Ctrl+K): due alzate, punti chiave manuali o automatici, allineamento lineare o in tempo reale, metriche e CSV.
- Bilanciere (Ctrl+B): Hough provvisorio dietro `ObjectBackend`, scala da diametro (450 mm) o due punti, traiettoria, h e v, CSV. Su video reale Hough sbaglia: serve di meglio.
- Aspetto: stili rapidi e propri (`~/.kinemetra/looks`), lato lontano, colori, spessori, alone; salvato per video (`.look.json`); vale in app ed export (Ctrl+Maiusc+V). Errori in `~/.kinemetra/errori.log`.

## Da fare (in ordine)
- [x] Fatti, da provare in app/video reali: ripresa tracking col secondo clic · valore di singoli angoli nascosto (Aspetto → «Singoli angoli») · goniometro sotto lo scheletro e scheletro colorato dentro l'arco (Aspetto → Angoli; Social ora verde come la bozza) · velocità scritte (0,35) e salvate, stessa lista in app ed export · clic su punto/linea nel video (finestrella: colore, spessore, nascondi; elenco «Elementi nascosti» con «Mostra» e «Ripristina i ritocchi» in Aspetto).
- [ ] Angoli propri (3 punti a scelta) = editor preset.
- [ ] Velocità: GPU/CPU fatto (`device.py`, da provare su RTX 3060); restano posa solo dal frame del clic dopo una ripresa e un solo passaggio sul video (decodifica unica).
- [ ] Scheletro tratteggiato con vista perfetta (clean "J"): capire il motivo (servono `.json`/`.npz`).
- [ ] Annotazione frame con scatole (COCO) per addestrare il rilevatore attrezzi; poi il rilevatore (licenza libera).
- [ ] Caviglia instabile (video reali e cache) · M2 bake-off (20-30 clip, Kinovea) · CLI bilanciere.
- Rimandati: editor preset, valgismo frontale, margine bordo regolabile, grafico nel video esportato.

## Decisioni prese
- Python 3.12, Windows; UI PySide6; camera singola; angoli 2D; preset YAML; scipy di base; motore proprio con `rtmlib`; tagli con ricodifica x264 esatta (`<base>_tNN.kinemetra.mp4`).
- Angoli interni di default (180° = estensione, anche oltre se iperesteso: continuo nel tempo); clinici con `--clinical` / casella. Caviglia = tibia vs asse tallone→punta (`type: lines`).
- Confronto: sia punti chiave manuali sia automatici; ogni fase dura la media delle due alzate. Tracking: dopo `max_lost` il tracker e la posa si fermano (niente lettura del resto) e l'atleta si riprende con un nuovo click (tratti uniti, `merge_tracks`) (16/12). Bilanciere: solo rilevatore addestrato, senza inseguitore classico (15/12); Hough provvisorio; architettura e licenza da definire.

## Decisioni aperte
- Modello di default e taglio del filtro (M2) · GPU e telefono/fps · architettura e licenza del rilevatore attrezzi · ffmpeg: build LGPL senza libx264 (l'ingest usa x264, build GPL esterna).
