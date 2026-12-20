"""Token del tema: stessi nomi di Quadra (`theme.css`), valori scuri di default, raggi quasi vivi."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Tokens:
    nome: str
    bg: str
    superficie: str
    incavo: str
    linea: str
    linea_forte: str
    testo: str
    testo_2: str
    testo_3: str
    accento: str
    su_accento: str          # testo sopra l'accento
    ok: str
    ritardo: str
    attenzione: str
    r_s: int = 2             # campi, chip
    r_m: int = 3             # bottoni, pannelli
    r_l: int = 4             # modali, schede (il video e la timeline hanno raggio 0)
    font_ui: tuple[str, ...] = ("Segoe UI Variable", "Segoe UI", "sans-serif")
    fs_s: int = 12           # secondario
    fs_m: int = 13           # corpo
    fs_l: int = 15           # titoli di pannello
    fs_xl: int = 20          # titolo di vista


DARK = Tokens(
    nome="scuro", bg="#1a1918", superficie="#232220", incavo="#141312", linea="#33312d",
    linea_forte="#4a473f", testo="#ebe6dc", testo_2="#a39b8d", testo_3="#766f63",
    accento="#d0693a", su_accento="#1a1918", ok="#5fa374", ritardo="#d4685a", attenzione="#d4a24a",
)

LIGHT = Tokens(
    nome="chiaro", bg="#f4f0e8", superficie="#fbf8f2", incavo="#ece7dc", linea="#ded7c9",
    linea_forte="#cdc4b2", testo="#2d2823", testo_2="#6a6256", testo_3="#978e80",
    accento="#b4532a", su_accento="#fbf8f2", ok="#5fa374", ritardo="#d4685a", attenzione="#d4a24a",
)


def mix(a: str, b: str, t: float) -> str:
    """Colore tra `a` e `b` (`t` = 0 → a, 1 → b), come `#rrggbb`."""
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))
