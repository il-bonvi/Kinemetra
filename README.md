# Kinemetra

App desktop per analizzare tecnicamente le alzate da video: rilevamento automatico delle articolazioni, angoli 2D, grafici sincronizzati ed esportazione di un video annotato. Nessun dato lascia il computer.

Stato e regole di lavoro: vedi `STATO.md`.

## Installazione pulita (Windows)
Da PowerShell, una volta sola per computer:
```
winget install Python.Python.3.12
winget install Gyan.FFmpeg
```
Chiudi e riapri PowerShell (serve perché Python e ffmpeg entrino nel PATH). Poi, nella cartella della repo:
```
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev,pose,ui]"
```
Se l'attivazione è bloccata: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, poi riprova.

Verifica: `ffmpeg -version`, `ffprobe -version` e `kinemetra --help` devono rispondere senza errori; poi `pytest tests/test_smoke.py`. Kinemetra cerca ffmpeg anche nelle cartelle di winget, quindi di solito funziona anche se il terminale non ha il PATH aggiornato. Se `ffprobe` non viene comunque trovato: riapri il terminale, oppure imposta `KINEMETRA_FFMPEG` con la cartella che contiene `ffmpeg.exe` e `ffprobe.exe`. Alla prima analisi i modelli vengono scaricati (serve internet, una volta).

Ogni nuova sessione: `.venv\Scripts\Activate.ps1`, poi i comandi sotto.

### GPU NVIDIA (facoltativo)
Senza questo passo Kinemetra funziona già, sulla CPU. Con una scheda NVIDIA (GTX/RTX) l'analisi è molto più veloce:
1. Installa i driver NVIDIA aggiornati.
2. Nel venv attivo: `pip uninstall -y onnxruntime onnxruntime-gpu` e poi `pip install "onnxruntime-gpu[cuda,cudnn]"`. L'extra installa i runtime CUDA/cuDNN compatibili con ONNX Runtime; da ONNX Runtime 1.27 le build GPU predefinite usano CUDA 13 e cuDNN 9.
3. Controllo: `python -c "import onnxruntime as o; o.preload_dlls(); print(o.get_available_providers())"` deve elencare `CUDAExecutionProvider` senza errori di DLL. Kinemetra precarica queste librerie automaticamente.

Poi non serve altro: in modalità Automatico (scheda Analisi → «Calcolo modelli», o `--device auto|gpu|cpu`) l'app usa la GPU se c'è, altrimenti la CPU; all'avvio dell'analisi la barra di stato dice quale. Schede AMD/Intel o integrate: nessun passo, resta la CPU. Con una GPU debole conviene `--mode lightweight`.

## Avvio
```
kinemetra ui [VIDEO]
kinemetra analyze VIDEO --preset squat --csv
kinemetra --help
```
Presets: squat, deadlift, lunge, power_clean, olympic (o un file .yaml).

## Interfaccia (taglio e navigazione)
`kinemetra ui` apre il player. Apri con Ctrl+O o trascinando il file (viene convertito a fps costanti).
Spazio play/pausa · K punto chiave · V cambia vista (video, solo scheletro su nero, affiancati; anche il menu accanto alla velocità) · ←/→ 1 frame · Maiusc+←/→ 10 frame · Home/Fine · [ ] velocita' (da 0,05x a 8x) · L ripete tra I e O · Ctrl+E salva i tagli (un clip per taglio, `<video>_tNN.kinemetra.mp4`).

Tagli (Ctrl+1): sotto il video compare una striscia di miniature. Clic e trascinamento scorrono il video; le maniglie gialle cambiano inizio e fine; Maiusc+trascina crea un taglio o sposta quello sotto il mouse. X (o Invio) nuovo taglio di 3 s · I/O inizio e fine del taglio sotto il cursore (fuori dai tagli: I ne comincia uno, O allunga il precedente) · ↑/↓ taglio precedente/successivo · Maiusc+I/O vai a inizio/fine · L ripeti · Canc elimina. «Tieni solo i tagli…» li salva, ne fa video a sé nella Libreria (stessi atleta, data, alzata e carico) e, dopo conferma, sposta nel Cestino il video originale con le sue analisi.

Ripetizioni: I all'inizio, O alla fine (o fermati sull'ultimo frame), M la segna (salvate accanto al video, `.reps.json`). Sopra la timeline: numero della rep e durata, clic sul numero per saltarci, `,` / `.` (o Pag↑/Pag↓) precedente e successiva, Maiusc+L la ripete in continuo, Per modificarla trascina il bordo sulla timeline; Maiusc+Canc la elimina. Nel grafico degli angoli inizio e fine sono righe tratteggiate con il numero in mezzo.

Scheda Analisi: A scegli l'atleta (clic sul riquadro) · Ctrl+R analizza (tracking, posa, angoli; la prima volta scarica i modelli) · S scheletro (menu accanto: entrambi i lati, solo destro o solo sinistro) · D angoli sul video (le spunte in tabella scelgono quali) · clic su Min/Max va a quel frame · Ctrl+Maiusc+E CSV. Cambiare preset, lato, convenzione (interna o clinica) o filtro ricalcola subito. Se accanto al video c'e' gia' un'analisi, si carica da sola. Per analizzare un taglio: Ctrl+Maiusc+O apre il clip selezionato.

## Confronto di due alzate
**Stanza Confronto** (pulsante grande in Home, o Ctrl+K): scegli A e B dal catalogo (servono video analizzati; filtri per atleta e alzata, elenco raggruppato per atleta, alzata o data), poi la rep o il video intero. «Affiancati» (con o senza video) o «Sovrapposti» (solo scheletro, caviglie allineate, rotella per ingrandire; sotto gli scheletri, scala di B con cursore (anche a rotella) e casella numerica e «Reset» (1,00), o automatica con «Auto» (uniforme su tibia+coscia+busto di A); di norma 1,00, proporzioni e angoli non cambiano). Tempo reale (di default) o 0–100 %; stessi comandi del video normale (passi, − / + velocità, Spazio, J, frecce, [ ], L) per entrambi. Sotto si scelgono uno o più angoli (un grafico ciascuno, A e B; ⤢ ricentra dopo lo zoom); «Goniometri» li disegna sui video affiancati. Il menu accanto agli angoli passa da angolo a velocità angolare; Allineamento per punti chiave: nel video K (o «Chiave [K]») mette fondo, lockout… con un nome; li trascini sulla timeline, doppio clic per rinominare. Nel Confronto «Punti chiave» fa coincidere quelli con lo stesso nome in A e B; si vedono sulla barra di avanzamento. «Trova punti chiave» li propone dal minimo o massimo di un angolo. «Metriche» apre la tabella A, B, differenza (durata, min, max, escursione, velocità di picco) con «Esporta CSV». Clic su una linea o un punto per nasconderlo, «Scheletro» (in alto, vale per A e B) per le parti e per rimettere: sono le stesse scelte del video normale, salvate nel suo `.look.json` (i colori restano quelli di A e B).

**Confronto dettagliato** (Analisi > Confronto dettagliato, Ctrl+Maiusc+K), con un video analizzato aperto. A e' il video corrente (con l'intervallo I/O); in B apri un altro video gia' analizzato (stesso atleta in periodi diversi, o un altro atleta). Nel pannello attivo (clic o Tab): I/O inizio e fine, K punto chiave, Maiusc+K lo toglie. "Trova punti chiave" li propone dai minimi/massimi di un angolo in entrambe le alzate. Allineamento: per punti chiave (le fasi hanno la durata media), lineare o tempo reale. Grandezza: angolo, velocita' angolare, velocita' normalizzata (gradi per 1 % di alzata). Tabella delle metriche e CSV.

## Bilanciere
Scheda Bilanciere: «Disegna sul video» (T), trascina dal centro del disco al bordo (il quadratino lo schiaccia), Invio conferma e avanza. Tra i frame disegnati il disco è interpolato: disegna sempre anche il punto più basso e il più alto. I disegni si salvano accanto al video (`.discs.json`). Scala: dal diametro del disco (450 mm, modificabile) o da due punti su una lunghezza nota nello stesso piano. Guardando il video la traiettoria è spenta: si sceglie in Aspetto ▸ Bilanciere (si disegna man mano o fissa, con o senza disco, colore, spessore, linea), nel Confronto con «Traiettoria ▾»; il grafico altezza e velocità verticale; tabella dei risultati e CSV (Ctrl+Maiusc+B).

### Addestrare il rilevatore dei dischi
Si fa in un venv a parte (`.venv-train`): vedi `docs/addestramento-dischi.md`.

## Aspetto
Scheda Aspetto: lato (entrambi, solo destro, solo sinistro), parti dello scheletro (testa, busto, braccia, avambracci, gambe, piedi), punti incerti (tratteggiati, nascosti, come gli altri; opzione per nascondere avambracci e piedi se incerti), lato lontano solo in intervalli di frame (segna I e O, poi «Aggiungi intervallo»: scheletro e angoli del lato lontano compaiono solo lì), stili rapidi (Social, Minimale, Mocap…) per video da social, stili propri da salvare e riapplicare (anche su altri video) con «Torna indietro» per rientrare nello stile di prima, lato lontano come il vicino, attenuato o automatico, colori personalizzati (palette, linee una per una, angoli uno per uno; i punti prendono di default il colore dell'angolo che hanno al centro, oppure per parte o uno solo), spessore di linee (anche diverso per sinistra e destra) e punti, forma dei punti, alone luminoso, ombra, colore dello sfondo; la vista (video, solo scheletro, affiancati) si sceglie anche qui, dimensione dei valori degli angoli, fondo e arco (goniometro: spessore, raggio, riempimento) personalizzabili; se nascondi una parte (es. i piedi) spariscono anche i suoi angoli (opzione). Le scelte si salvano per video (`*.kinemetra.look.json`). Si applica subito al video e vale nell'esportazione.

## Video annotato
File > Esporta video annotato (Ctrl+Maiusc+V), dopo aver analizzato il video e/o seguito il bilanciere. Il video esportato è quello che vedi in app: la vista scelta (video, solo scheletro su nero, affiancati), scheletro, angoli spuntati e traiettoria, con l'aspetto impostato. Il bottone è anche nella scheda Aspetto; la finestra chiede solo se esportare tra I e O, l'altezza massima; la velocità (anche rallentato: 0,5x, 0,25x, 0,1x, con i frame ripetuti perché il file scorra fluido). Gli angoli mostrati sono quelli spuntati nella tabella. Senza audio.

## Modelli e video
Modelli (`*.onnx`), video e cache non fanno parte della repo: vanno in una cartella locale indicata nelle impostazioni (vedi `docs/` quando disponibile).
