"""Formato del tempo mostrato nell'interfaccia."""

from __future__ import annotations


def format_time(frame: int, fps: float) -> str:
    """`mm:ss.cc` del frame (centesimi arrotondati: niente `00:60.00`)."""
    cs = round(frame / fps * 100) if fps > 0 else 0
    return f"{cs // 6000:02d}:{(cs % 6000) / 100:05.2f}"
