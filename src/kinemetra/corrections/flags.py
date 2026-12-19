"""Segni di un punto corretto, forma di un record di frame, controllo del punto."""

from kinemetra.pose.skeleton import MEASURED

OCCLUDED, INTERPOLATED = 1, 2   # bit: nascosto (a stima) · calcolato tra due frame corretti
Record = dict  # {"reviewed": bool, "points": {nome: [x, y, x_originale, y_originale, segni]}}


def check_point(frame: int, name: str) -> None:
    if frame < 0:
        raise ValueError("Frame non valido.")
    if name not in MEASURED:
        raise ValueError(f"Punto non correggibile: {name} (solo i punti misurati; i derivati si ricalcolano).")
