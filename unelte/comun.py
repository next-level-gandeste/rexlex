"""Funcții comune pentru convertoarele RexLex."""
import re
import unicodedata

# Diacritice vechi (cu sedilă) -> forma corectă (cu virgulă)
_DIACRITICE = str.maketrans({"ş": "ș", "Ş": "Ș", "ţ": "ț", "Ţ": "Ț"})


def curata(text: str) -> str:
    """Normalizează spațiile și diacriticele unui fragment de text."""
    text = text.translate(_DIACRITICE)
    text = text.replace(" ", " ").replace("​", "")
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+([,;.:)])", r"\1", text)
    text = re.sub(r"\(\s+", "(", text)
    return text.strip()


def slug(text: str) -> str:
    """'Articolul 8^1' -> '8-1'; 'Art. I' -> 'i'."""
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    t = re.sub(r"[^A-Za-z0-9]+", "-", t).strip("-").lower()
    return t or "x"


_NR_ART = re.compile(
    r"^(?:articolul|article|art\.?)\s*([0-9IVXLC]+(?:\s*\^\s*\d+)?[a-z]?)",
    re.IGNORECASE,
)


def id_articol(titlu: str) -> str:
    m = _NR_ART.match(titlu.strip())
    if m:
        return "art-" + slug(m.group(1))
    return slug(titlu)


class Iduri:
    """Garantează id-uri unice într-un act."""

    def __init__(self, prefix: str = ""):
        self.prefix = prefix
        self.folosite: set[str] = set()

    def nou(self, baza: str) -> str:
        baza = self.prefix + baza
        cand, i = baza, 2
        while cand in self.folosite:
            cand = f"{baza}-{i}"
            i += 1
        self.folosite.add(cand)
        return cand
