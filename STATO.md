# STATO — Kinemetra
Aggiornato: 17/12/2026 · Tappa: M1 completa + UI, confronto, bilanciere, export · UX Aspetto fatta; prossimo: lavoro sul modello (M5 editor punti)
## Fatto
- M1: `ingest`, `track`, `pose` (RTMPose Halpe26, cache `.npz`+`.json` v1), `process` (buchi <=0,2 s, Butterworth 6 Hz, lato vicino), `angles`, `analyze`. Provato su un video reale (power clean, da destra).
- UI `kinemetra ui [video]`: tagli esatti al frame e scheda Analisi (atleta col clic, posa, angoli sul video, grafico, min/max, preset, CSV). Test solo su dati sintetici; da provare con alzate reali.
- Confronto (Ctrl+K): due alzate, punti chiave manuali o automatici, allineamento lineare o in tempo reale, metriche e CSV.
- Bilanciere (Ctrl+B): Hough provvisorio dietro `ObjectBackend`, scala da diametro (450 mm) o due punti, traiettoria, h e v, CSV. Su video reale Hough sbaglia: serve di meglio.
- Aspetto: stili rapidi e propri (`~/.kinemetra/looks`), lato lontano, colori, spessori, alone; salvato per video (`.look.json`); vale in app ed export (Ctrl+Maiusc+V). Errori in `~/.kinemetra/errori.log`.
## Da fare (in ordine)
- [ ] UX: scheda Aspetto riordinata in sezioni comprimibili, «Esporta» fisso (17/12, da provare in app). Restano da riordinare Tagli, Analisi, Bilanciere.
- [ ] M5 editor punti: FATTO il motore (`corrections/`: file `.corr.json` a parte, stati auto/corretto/confermato, ripristina, annulla/ripeti, variazioni e bias per punto; `load_analysis` le applica). Manca l'interfaccia (trascinare i punti, conferma frame, salta ai frame da rivedere) e l'export per l'addestramento. Decisione aperta: dove sta l'editor (scheda «Correggi» vs finestra a parte).
- [x] Selettore modello posa nella scheda Analisi (Leggero s / Bilanciato m / Preciso x, salvato; cambiando modello «Analizza» rifà la posa col tracking salvato e sostituisce la cache; da provare su RTX 3060). Resta: prova su caviglia.
- [x] Fatti, da provare in app: ripresa tracking col secondo clic · singoli angoli nascosti · goniometro · velocità scritte · clic su punto/linea nel video (finestrella, «Elementi nascosti», «Ripristina i ritocchi»).
- [ ] Velocità: GPU/CPU fatto (`device.py`, da provare su RTX 3060); restano posa solo dal frame del clic dopo una ripresa e un solo passaggio sul video (decodifica unica).
- [ ] Scheletro tratteggiato con vista perfetta (clean "J"): capire il motivo (servono `.json`/`.npz`).
- [ ] Annotazione frame con scatole (COCO) per addestrare il rilevatore attrezzi; poi il rilevatore (licenza libera).
- [ ] Caviglia instabile · M2 bake-off (20-30 clip; verità = frame corretti in M5, non Kinovea) · CLI bilanciere.
- Rimandati: editor preset (angoli propri a 3 punti), valgismo frontale, margine bordo regolabile, grafico nel video esportato.
## Decisioni prese
- Python 3.12, Windows; UI PySide6; camera singola; angoli 2D; preset YAML; scipy di base; motore proprio con `rtmlib`; tagli con ricodifica x264 esatta (`<base>_tNN.kinemetra.mp4`).
- Angoli interni di default (180° = estensione, anche oltre se iperesteso: continuo nel tempo); clinici con `--clinical` / casella. Caviglia = tibia vs asse tallone→punta (`type: lines`).
- Confronto: sia punti chiave manuali sia automatici; ogni fase dura la media delle due alzate. Tracking: dopo `max_lost` il tracker e la posa si fermano (niente lettura del resto) e l'atleta si riprende con un nuovo click (tratti uniti, `merge_tracks`) (16/12). Bilanciere: solo rilevatore addestrato, senza inseguitore classico (15/12); Hough provvisorio; architettura e licenza da definire.
## Decisioni aperte
- Modello di default e taglio del filtro (M2) · GPU e telefono/fps · architettura e licenza del rilevatore attrezzi · ffmpeg: build LGPL senza libx264 (l'ingest usa x264, build GPL esterna).
