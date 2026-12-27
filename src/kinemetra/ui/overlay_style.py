"""Aspetto di scheletro e angoli sul video: lo stesso per la vista e per l'esportazione."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace

PARTS = [("head", "Testa"), ("torso", "Busto"), ("arms", "Braccia"), ("forearms", "Avambracci"),
         ("legs", "Gambe"), ("feet", "Piedi")]
ALL_PARTS = frozenset(k for k, _ in PARTS)
TRAIL_MODES = (("Nessuna scia", "off"), ("Si disegnano", "grow"), ("Intere", "full"))
TRAIL_JOINTS = (("Anca", "hip"), ("Spalla", "shoulder"), ("Ginocchio", "knee"))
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
    "nose": "head", "neck": "head", "hip_center": "torso",
    "l_shoulder": "torso", "r_shoulder": "torso", "l_hip": "torso", "r_hip": "torso",
    "l_elbow": "arms", "r_elbow": "arms", "l_wrist": "forearms", "r_wrist": "forearms",
    "l_knee": "legs", "r_knee": "legs", "l_ankle": "legs", "r_ankle": "legs",
    "l_heel": "feet", "r_heel": "feet", "l_toe": "feet", "r_toe": "feet",
}

# Colori (sinistro, destro, centro) in RGB.
PALETTES = {
    "Standard": ((80, 170, 255), (255, 170, 60), (235, 235, 235)),
    "Bianco": ((255, 255, 255), (255, 255, 255), (255, 255, 255)),
    "Caldo": ((255, 215, 70), (255, 95, 60), (255, 240, 220)),
    "Freddo": ((90, 200, 255), (150, 120, 255), (225, 240, 255)),
    "Verde": ((60, 225, 60), (60, 225, 60), (60, 225, 60)),
}
CUSTOM = "Personalizzata"
SIDES = [("Entrambi i lati", None), ("Solo lato vicino", "near"), ("Solo lato lontano", "far"),
         ("Lato lontano solo negli intervalli", "ranges")]
POINT_MODES = [("Come gli angoli", "angle"), ("Come le linee", "lines"), ("Per parte", "part"), ("Un solo colore", "single")]
DEFAULT_CUSTOM = ("#50aaff", "#ffaa3c", "#ebebeb")                      # sinistro, destro, centro
DEFAULT_PART_COLORS = ("#ebebeb", "#ebebeb", "#ffaa3c", "#ffd23c", "#50aaff", "#50e0a0")  # come PARTS
POINT_STYLES = [("Pieno", "fill"), ("Anello", "ring"), ("Pieno con bordo scuro", "dark"),
                ("Pieno con bordo bianco", "white")]
FAR_LOOKS = [("Automatico (come i punti incerti)", "auto"), ("Come il lato vicino", "normal"),
             ("Attenuato", "faded")]
BAR_PATHS = [("Nessuna", "off"), ("Si disegna man mano", "grow"), ("Fissa (tutta la rep)", "full")]
BAR_LINES = [("Continua", "solid"), ("Tratteggiata", "dash"), ("Punteggiata", "dot")]
UNCERTAIN = [("Tratteggiati", "dashed"), ("Nascosti", "hidden"), ("Come gli altri", "normal")]


# Stili rapidi e stili salvati: tutti i campi di aspetto (non lato, parti, intervalli, incerti).
NOT_LOOK = ("side", "far_mode", "far_ranges", "parts", "uncertain", "hide_distal_uncertain",
            "vertex_colors", "near_side", "angles_follow_parts", "hidden_angles", "bar_path", "bar_disc")
_BASE_LOOK = dict(palette="Standard", point_mode="angle", bone_colors=(), angle_colors=(), bone_width=2.0,
                  width_left=0.0, width_right=0.0, point_size=3.5, point_style="fill", line_opacity=0.9,
                  glow=0.0, shadow=False, bg_color="#000000", show_points=True,
                  angle_scale=1.0, angle_box=True, box_opacity=0.6, arc_show=True, arc_width=2.0,
                  arc_radius=1.0, arc_fill=0.0, arc_under=False, arc_bones=False, bone_widths=(), hidden_bones=(),
                  point_colors=(), point_sizes=(), hidden_points=(), far_look="auto", far_opacity=0.45, show_hip_center=False,
                  bar_color="#ff50c8", bar_width=2.0, bar_stroke="dot", bar_opacity=1.0, bar_dot=True)
QUICK_STYLES = {
    "Standard": dict(_BASE_LOOK),
    "Social": dict(_BASE_LOOK, palette="Verde", point_mode="angle", bone_width=4.5, point_size=5.5,
                   point_style="white", line_opacity=1.0, angle_scale=1.3, arc_width=3.0, arc_under=True,
                   bar_width=4.0),
    "Minimale": dict(_BASE_LOOK, palette="Bianco", bone_width=1.5, show_points=False, line_opacity=0.8,
                     angle_box=False),
    "Mocap": dict(_BASE_LOOK, palette="Freddo", point_mode="lines", bone_width=2.5, point_style="ring",
                  point_size=4.5, glow=0.4, bg_color="#0b0e14", line_opacity=1.0),
}


def _rgb(hexcolor: str) -> tuple[int, int, int]:
    h = hexcolor.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


@dataclass(frozen=True)
class OverlayStyle:
    side: str | None = None                 # None = entrambi, "left" / "right"
    far_mode: str = "always"                # con side=None, lato lontano dalla camera: always | never | ranges
    far_ranges: tuple = ()                  # ((primo, ultimo), ...) frame in cui si vede il lato lontano
    far_look: str = "auto"                  # lato lontano: auto (tratteggio se incerto) | normal | faded
    far_opacity: float = 0.45               # opacita' del lato lontano se faded
    near_side: str | None = None            # lato vicino alla camera (lo imposta l'app, non salvato)
    show_hip_center: bool = False           # punto derivato al centro del bacino
    parts: frozenset = ALL_PARTS            # parti dello scheletro mostrate
    uncertain: str = "dashed"               # punti non affidabili: dashed | hidden | normal
    hide_distal_uncertain: bool = False     # avambracci e piedi incerti: nascosti
    palette: str = "Standard"               # nome in PALETTES oppure "Personalizzata"
    custom: tuple = DEFAULT_CUSTOM          # colori delle linee (sx, dx, centro) se personalizzata
    bone_colors: tuple = ()                 # (("a|b", "#rrggbb"), ...) colore di singole linee
    angle_colors: tuple = ()                # (("id angolo", "#rrggbb"), ...) colore di singoli angoli
    bone_widths: tuple = ()                 # (("a|b", spessore), ...) ritocchi fatti cliccando sul video
    hidden_bones: tuple = ()                # ("a|b", ...) linee nascoste
    point_colors: tuple = ()                # (("punto", "#rrggbb"), ...)
    point_sizes: tuple = ()                 # (("punto", dimensione), ...)
    hidden_points: tuple = ()               # ("punto", ...) punti nascosti
    hidden_angles: tuple = ()               # id degli angoli di cui non si mostra il valore sul video
    vertex_colors: tuple = ()               # (("punto", "#rrggbb"), ...) calcolato dall'app, non salvato
    point_mode: str = "angle"               # colore dei punti: come gli angoli | linee | per parte | unico
    part_colors: tuple = DEFAULT_PART_COLORS
    point_color: str = "#ffffff"
    bone_width: float = 2.0                 # spessore delle linee (centro, e dei lati se non scelti)
    width_left: float = 0.0                 # 0 = come bone_width
    width_right: float = 0.0
    point_size: float = 3.5
    point_style: str = "fill"               # fill | ring | dark | white
    line_opacity: float = 0.9               # opacita' delle linee affidabili
    glow: float = 0.0                       # alone luminoso attorno a linee e punti (0 = nessuno)
    shadow: bool = False                    # ombra scura sotto le linee: si leggono meglio sul video
    bg_color: str = "#000000"               # sfondo di "solo scheletro" e della meta' destra di "affiancati"
    show_points: bool = True
    angle_scale: float = 1.0                # dimensione di valori e archi
    angle_box: bool = True                  # fondo scuro dietro i valori
    box_opacity: float = 0.6                # opacita' del fondo dei valori
    arc_show: bool = True                   # arco ("goniometro") negli angoli tra tre punti
    arc_width: float = 2.0
    arc_radius: float = 1.0                 # moltiplicatore del raggio dell'arco
    arc_fill: float = 0.0                   # riempimento dello spicchio (0 = nessuno)
    arc_under: bool = False                 # archi sotto lo scheletro (lo scheletro li copre)
    arc_bones: bool = False                 # i segmenti dentro al goniometro prendono il colore dell'angolo
    angles_follow_parts: bool = True        # niente angolo se uno dei suoi punti e' nascosto

    bar_path: str = "off"                   # traiettoria del bilanciere: off | grow | full (vedi BAR_PATHS)
    bar_disc: bool = False                  # anche il cerchio del disco
    bar_color: str = "#ff50c8"
    bar_width: float = 2.0
    bar_stroke: str = "dot"                 # solid | dash | dot
    bar_opacity: float = 1.0
    bar_dot: bool = True                    # pallino in punta alla traiettoria che si disegna
    trail: str = "off"                      # scie delle articolazioni: off | grow | full (vedi TRAIL_MODES)
    trail_joints: tuple[str, ...] = ("hip", "shoulder", "knee")

    def hides_side(self, name: str) -> bool:
        """Il punto e' dell'altro lato rispetto a quello scelto."""
        return (self.side == "right" and name.startswith("l_")) or (
            self.side == "left" and name.startswith("r_"))

    def angle_hidden(self, kind: str, names: list[str]) -> bool:
        """L'angolo non si disegna se e' nascosto uno dei segmenti che lo formano (non i suoi punti)."""
        pairs = {"joint": [(0, 1), (1, 2)], "lines": [(0, 1), (2, 3)], "segment": [(0, 1)]}.get(kind, [])
        for i, j in pairs:
            if j >= len(names):
                continue
            a, b = names[i], names[j]
            part = BONE_PART.get((a, b)) or BONE_PART.get((b, a)) or POINT_PART[a]
            if part not in self.parts or self.hides_side(a) or self.hides_side(b):
                return True
        return False

    def hides_uncertain(self, part: str) -> bool:
        return self.uncertain == "hidden" or (self.hide_distal_uncertain and part in DISTAL)

    def hides_point(self, name: str) -> bool:
        """Punto o angolo che lo usa da nascondere per parte o per lato."""
        return self.hides_side(name) or POINT_PART[name] not in self.parts

    def at_frame(self, frame: int, near: str | None) -> OverlayStyle:
        """Lo stesso stile al frame dato: il lato lontano si vede solo se la regola lo prevede."""
        if self.side in ("near", "far"):                 # scelta rispetto alla camera: si traduce nel lato vero
            if near not in ("left", "right"):
                return replace(self, side=None)          # lato vicino non ancora noto: si vede tutto
            other = "right" if near == "left" else "left"
            return replace(self, side=near if self.side == "near" else other, near_side=near)
        if near not in ("left", "right"):
            return self
        if self.side is not None or self.far_mode == "always" or (
                self.far_mode == "ranges" and any(a <= frame <= b for a, b in self.far_ranges)):
            return replace(self, near_side=near)
        return replace(self, side=near, near_side=near)

    def width_of(self, a: str, b: str) -> float:
        """Spessore dell'osso a-b: del lato se i due punti sono dello stesso lato, altrimenti centrale."""
        own = dict(self.bone_widths).get(f"{a}|{b}")
        if own:
            return own
        if a.startswith("l_") and b.startswith("l_"):
            return self.width_left or self.bone_width
        if a.startswith("r_") and b.startswith("r_"):
            return self.width_right or self.bone_width
        return self.bone_width

    def is_far(self, name: str) -> bool:
        """Punto del lato lontano dalla camera (solo se si vedono entrambi i lati)."""
        if self.side is not None or self.near_side not in ("left", "right"):
            return False
        return name.startswith("r_" if self.near_side == "left" else "l_")

    def bone_rgb(self, a: str, b: str) -> tuple[int, int, int]:
        for k, c in self.bone_colors:
            if k == f"{a}|{b}":
                return _rgb(c)
        return self.line_color(a if a[:2] == b[:2] else "")      # osso tra i due lati: colore centrale

    def line_color(self, name: str) -> tuple[int, int, int]:
        if self.palette == CUSTOM:
            left, right, center = (_rgb(c) for c in self.custom)
        else:
            left, right, center = PALETTES.get(self.palette, PALETTES["Standard"])
        return left if name.startswith("l_") else right if name.startswith("r_") else center

    def bone_hidden(self, a: str, b: str) -> bool:
        return f"{a}|{b}" in self.hidden_bones

    def point_hidden(self, name: str) -> bool:
        return name in self.hidden_points

    def size_of(self, name: str) -> float:
        return dict(self.point_sizes).get(name) or self.point_size

    def point_rgb(self, name: str) -> tuple[int, int, int]:
        own = dict(self.point_colors).get(name)
        if own:
            return _rgb(own)
        if self.point_mode == "single":
            return _rgb(self.point_color)
        if self.point_mode == "angle":
            for k, c in self.vertex_colors:
                if k == name:
                    return _rgb(c)
            return self.line_color(name)
        if self.point_mode == "part":
            return _rgb(self.part_colors[[k for k, _ in PARTS].index(POINT_PART[name])])
        return self.line_color(name)

    def with_look(self, name: str) -> OverlayStyle:
        """Applica uno stile rapido: cambia solo l'aspetto, non lato, parti, intervalli e incerti."""
        return replace(self, **QUICK_STYLES[name])

    def look_dict(self) -> dict:
        """Solo i campi di aspetto (per salvare uno stile), pronti per JSON."""
        d = self.to_dict()
        return {k: v for k, v in d.items() if k not in NOT_LOOK}

    def with_look_dict(self, look: dict) -> OverlayStyle:
        """Applica uno stile salvato: cambia solo l'aspetto."""
        merged = {**self.to_dict(), **{k: v for k, v in look.items() if k not in NOT_LOOK}}
        return OverlayStyle.from_dict(merged)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["parts"] = sorted(self.parts)
        d["far_ranges"] = [list(r) for r in self.far_ranges]
        del d["vertex_colors"], d["near_side"]
        return d

    @classmethod
    def from_dict(cls, d: dict) -> OverlayStyle:
        """Da un dizionario salvato; i campi mancanti o non validi restano ai valori di default."""
        base, out = cls(), {}
        for k, v in d.items():
            if k not in base.__dataclass_fields__ or k in ("vertex_colors", "near_side"):
                continue
            if k == "parts":
                v = frozenset(x for x in v if x in ALL_PARTS)
            elif k == "far_ranges":
                v = tuple((int(a), int(b)) for a, b in v)
            elif k in ("glow", "line_opacity", "box_opacity", "arc_width", "arc_radius", "arc_fill", "width_left", "width_right", "bone_width",
                       "point_size", "angle_scale", "far_opacity",
                       "bar_width", "bar_opacity"):
                v = float(v)
            elif k in ("hidden_angles", "hidden_bones", "hidden_points", "trail_joints"):
                v = tuple(str(x) for x in v)
            elif k in ("bone_widths", "point_sizes"):
                v = tuple((str(a), float(b)) for a, b in v)
            elif k == "point_colors":
                v = tuple((str(a), str(b)) for a, b in v)
            elif k in ("bone_colors", "angle_colors"):
                v = tuple((str(a), str(b)) for a, b in v)
            elif k in ("custom", "part_colors"):
                v = tuple(str(x) for x in v)
                if len(v) != len(getattr(base, k)):
                    continue
            out[k] = v
        return replace(base, **out)
