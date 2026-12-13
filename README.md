# Kinemetra

App desktop per analizzare tecnicamente le alzate da video: rilevamento automatico delle articolazioni, angoli 2D, grafici sincronizzati ed esportazione di un video annotato. Nessun dato lascia il computer.

Stato e regole di lavoro: vedi `STATO.md`.

## Avvio
```
pip install -e ".[dev,pose]"
kinemetra --help
kinemetra analyze VIDEO --preset squat --csv
```
Presets: squat, deadlift, lunge, power_clean, olympic (o un file .yaml). Richiede ffmpeg nel PATH (o KINEMETRA_FFMPEG).

## Modelli e video
Modelli (`*.onnx`), video e cache non fanno parte della repo: vanno in una cartella locale indicata nelle impostazioni (vedi `docs/` quando disponibile).
