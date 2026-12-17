"""Correzione manuale dei punti (M5): archivio delle correzioni, salvataggio, statistiche."""

from kinemetra.corrections.persist import corrections_path, load_corrections, save_corrections
from kinemetra.corrections.store import AUTO, CONFIRMED, CORRECTED, Corrections, Variation

__all__ = ["AUTO", "CONFIRMED", "CORRECTED", "Corrections", "Variation", "corrections_path",
           "load_corrections", "save_corrections"]
