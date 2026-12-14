# Kinemetra

App desktop per analizzare tecnicamente le alzate da video: rilevamento automatico delle articolazioni, angoli 2D, grafici sincronizzati ed esportazione di un video annotato. Nessun dato lascia il computer.

Stato e regole di lavoro: vedi `STATO.md`.

## Avvio
```
pip install -e ".[dev,pose,ui]"
kinemetra --help
kinemetra ui [VIDEO]
kinemetra analyze VIDEO --preset squat --csv
```
Presets: squat, deadlift, lunge, power_clean, olympic (o un file .yaml). Richiede ffmpeg nel PATH (o KINEMETRA_FFMPEG).

## Interfaccia (taglio e navigazione)
`kinemetra ui` apre il player. Apri con Ctrl+O o trascinando il file (viene convertito a fps costanti).
Spazio play/pausa · ←/→ 1 frame · Maiusc+←/→ 10 frame · Home/Fine · [ ] velocita' · I/O inizio/fine · Invio aggiunge il taglio · L ripete tra I e O · Canc elimina · Ctrl+E esporta (un clip per taglio, `<video>_tNN.kinemetra.mp4`).

Scheda Analisi: A scegli l'atleta (clic sul riquadro) · Ctrl+R analizza (tracking, posa, angoli; la prima volta scarica i modelli) · S scheletro · D angoli sul video (le spunte in tabella scelgono quali) · clic su Min/Max va a quel frame · Ctrl+Maiusc+E CSV. Cambiare preset, lato, convenzione (interna o clinica) o filtro ricalcola subito. Se accanto al video c'e' gia' un'analisi, si carica da sola. Per analizzare un taglio: Ctrl+Maiusc+O apre il clip selezionato.

## Confronto di due alzate
Con un video analizzato aperto: Ctrl+K (o Analisi > Confronta). A e' il video corrente (con l'intervallo I/O); in B apri un altro video gia' analizzato (stesso atleta in periodi diversi, o un altro atleta). Nel pannello attivo (clic o Tab): I/O inizio e fine, K punto chiave, Maiusc+K lo toglie. "Trova punti chiave" li propone dai minimi/massimi di un angolo in entrambe le alzate. Allineamento: per punti chiave (le fasi hanno la durata media), lineare o tempo reale. Grandezza: angolo, velocita' angolare, velocita' normalizzata (gradi per 1 % di alzata). Tabella delle metriche e CSV.

## Modelli e video
Modelli (`*.onnx`), video e cache non fanno parte della repo: vanno in una cartella locale indicata nelle impostazioni (vedi `docs/` quando disponibile).
