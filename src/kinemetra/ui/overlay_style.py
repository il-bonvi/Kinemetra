"""Aspetto di scheletro e angoli sul video: lo stesso per la vista e per l'esportazione."""

from __future__ import annotations

from dataclasses import dataclass

PARTS = [("head", "Testa"), ("torso", "Busto"), ("arms", "Braccia"), ("forearms", "Avambracci"),
         ("legs", "Gambe"), ("feet", "Piedi")]
ALL_PARTS = frozenset(k for k, _ in PARTS)
DISTAL = frozenset({"forearms", "feet"})   # le parti che spesso si perdono: opzione "nascondi se incerte"

# A quale parte appartiene ogni osso e ogni punto.
BONE_PART = {
    ("neck", "nose"): "head",
    ("l_shoulder", "r_shoulder"): "torso", ("l_hip", "r_hip"): "torso",
    ("l_shoulder", "l_hip"): "torso", ("r_shoulder", "r_hip"): "torso",
    ("l_shoulder", "l_elbow"): "arms", ("r_shoulder", "r_elbow"): "arms",
    ("l_elbow", "l_wrist"): "forearms", ("r_elbow", "r_wrist"): "forearms",
    ("l_hip", "l_knee"): "legs", ("l_knee", "l_ankle"): "legs",
    ("r_hip", "r_knee"): "legs", ("r_knee", "r_ankle"): "legs",
    ("l_ankle", "l_heel"): "feet", ("l_ankle", "l_toe"): "feet", ("l_heel", "l_toe"): "feet",
    ("r_ankle", "r_heel"): "feet", ("r_ankle", "r_toe"): "feet", ("r_heel", "r_toe"): "feet",
}
POINT_PART = {
    "nose": "head", "neck": "torso", "hip_center": "torso",
    "l_shoulder": "torso", "r_shoulder": "torso", "l_hip": "torso", "r_hip": "torso",
    "l_elbow": "arms", "r_elbow": "arms", "l_wrist": "forearms", "r_wrist": "forearms",
    "l_knee": "legs", "r_knee": "legs", "l_ankle": "legs", "r_ankle": "legs",
    "l_heel": "feet", "r_heel": "feet", "l_toe": "feet", "r_toe": "feet",
}

# Colori (sinistro, destro, centro) in RGB.
PALETTES = {
    "Standard": ((80, 170, 255), (255, 170, 60), (235, 235, 235)),
    "Bianco": ((255, 255, 255), (255, 255, 255), (255, 255, 255)),
    "Neon": ((0, 255, 170), (255, 60, 200), (255, 255, 255)),
    "Caldo": ((255, 215, 70), (255, 95, 60), (255, 240, 220)),
    "Freddo": ((90, 200, 255), (150, 120, 255), (225, 240, 255)),
}
SIDES = [("Entrambi i lati", None), ("Solo destro", "right"), ("Solo sinistro", "left")]
UNCERTAIN = [("Tratteggiati", "dashed"), ("Nascosti", "hidden"), ("Come gli altri", "normal")]


@dataclass(frozen=True)
class OverlayStyle:
    side: str | None = None                 # None = entrambi, "left" / "right"
    parts: frozenset = ALL_PARTS            # parti dello scheletro mostrate
    uncertain: str = "dashed"               # punti non affidabili: dashed | hidden | normal
    hide_distal_uncertain: bool = False     # avambracci e piedi incerti: nascosti
    palette: str = "Standard"
    bone_width: float = 2.0
    point_size: float = 3.5
    show_points: bool = True
    angle_scale: float = 1.0                # dimensione di valori e archi
    angle_box: bool = True                  # fondo scuro dietro i valori

    def hides_side(self, name: str) -> bool:
        """Il punto e' dell'altro lato rispetto a quello scelto."""
        return (self.side == "right" and name.startswith("l_")) or (
            self.side == "left" and name.startswith("r_"))

    def hides_uncertain(self, part: str) -> bool:
        return self.uncertain == "hidden" or (self.hide_distal_uncertain and part in DISTAL)
