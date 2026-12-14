"""Attrezzo (bilanciere, disco, manubrio...): rilevamento dietro `ObjectBackend`, scala,
traiettoria e metriche. Tutto 2D nel piano dell'immagine, senza dipendenze dall'interfaccia."""

from kinemetra.barbell.base import Detection, ObjectBackend
from kinemetra.barbell.metrics import BarMetrics, bar_metrics
from kinemetra.barbell.scale import Scale
from kinemetra.barbell.trajectory import Trajectory, build_trajectory

__all__ = ["Detection", "ObjectBackend", "Scale", "Trajectory", "build_trajectory",
           "BarMetrics", "bar_metrics"]
