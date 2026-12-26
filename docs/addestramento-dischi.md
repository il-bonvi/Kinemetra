# Addestrare il rilevatore dei dischi (RF-DETR Nano)

L'app usa `.venv`; per addestrare se ne usa un secondo, `.venv-train`, così le due installazioni non si disturbano (le librerie di addestramento portano `onnxruntime` per CPU e un altro OpenCV).

## Prima volta (passi 1–5)

### 1. Apri PowerShell nella cartella di Kinemetra

Se a inizio riga vedi `(.venv)`, esci:
```powershell
deactivate
```

### 2. Crea il venv
```powershell
py -3.12 -m venv .venv-train
```
Non stampa nulla: è normale.

### 3. Attivalo
```powershell
.venv-train\Scripts\Activate.ps1
```
A inizio riga deve comparire `(.venv-train)`. Se PowerShell blocca lo script:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```
e riprova.

### 4. Installa le librerie (qualche GB)
```powershell
python -m pip install --upgrade pip
pip install -e ".[train]"
```

### 5. Attiva la GPU
Controlla il driver:
```powershell
nvidia-smi
```
In alto a destra c'è `CUDA Version`. Se è **13.2 o più**, vai avanti. Se è più bassa, aggiorna il driver NVIDIA, riavvia e riparti dal passo 1 saltando il 2.

Sostituisci PyTorch (versione CPU) con quella per GPU:
```powershell
pip uninstall -y torch torchvision
pip install torch==2.14.1 torchvision==0.29.1 --index-url https://download.pytorch.org/whl/cu132
```
Versioni e comandi ufficiali (controllati il 26/12/2026): https://pytorch.org/get-started/previous-versions/

Controllo:
```powershell
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```
Deve stampare `True` e il nome della scheda.

## Ogni volta che addestri (passi 6–7)

### 6. Esporta il dataset dall'app
L'app parte dal **suo** venv: apri una seconda finestra di PowerShell nella cartella.
```powershell
.venv\Scripts\Activate.ps1
kinemetra ui
```
Scheda **Bilanciere** (Ctrl+4) → **Esporta dataset dischi…**, scegliendo una cartella **fuori dalla repo** (per esempio `C:\KinemetraDati`). Dentro viene creata `dischi`, con `train` e `valid`. Servono frame confermati in almeno due video.

### 7. Addestra
In una finestra con `(.venv-train)` (se l'hai chiusa: passi 1 e 3):
```powershell
kinemetra train-discs "C:\KinemetraDati\dischi"
```
La prima volta scarica i pesi pre-addestrati (serve internet). Alla fine stampa `Modello pronto:` e il percorso.

Risultati in `C:\KinemetraDati\modello-dischi` (circa 1 GB):
- `dischi.onnx`: il modello;
- `metrics.csv`: i numeri dell'addestramento.

Opzioni: `--epochs 60` (predefinito), `--batch 4` (predefinito), `-o cartella` per cambiare destinazione.

## Problemi
- `CUDA out of memory`: chiudi l'app e gli altri programmi, poi aggiungi `--batch 2`.
- `PyTorch non vede la GPU`: rifai il passo 5.
- `Mancano le librerie di addestramento`: non sei in `(.venv-train)`, oppure manca il passo 4.
- `Nessun frame in «valid»`: servono dischi confermati in almeno due video diversi.
