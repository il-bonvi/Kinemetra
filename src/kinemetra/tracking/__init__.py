"""Selezione e tracking dell'atleta."""

from kinemetra.tracking.boxes import select_at_click
from kinemetra.tracking.detector import PersonDetector, RtmlibDetector
from kinemetra.tracking.tracker import Track, track_athlete

__all__ = ["PersonDetector", "RtmlibDetector", "Track", "select_at_click", "track_athlete"]
