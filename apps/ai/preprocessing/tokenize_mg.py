"""Découpage du malgache en mots et en phrases.

Décision de conception : l'apostrophe sépare deux mots (« tantaran'i » = « tantaran » + « i »),
car elle marque une élision entre deux mots. Le trait d'union relie les mots composés (« zava-nitranga »).
"""
import re

# Abréviations après lesquelles un point ne termine pas la phrase. Liste de départ, à compléter avec un linguiste.
ABBREVIATIONS = frozenset({"dr", "pr", "prof", "mr", "mme", "mlle", "st", "ste", "etc", "cf", "vol", "fig",
                           "no", "p", "pp", "jr", "sr"})

_WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*|\d+(?:[.,]\d+)*")
_END = re.compile(r"([.!?\u2026]+[\"')\]]*)(\s+)")


def words(text: str) -> list[str]:
    """Liste des mots (lettres et nombres), ponctuation exclue."""
    return _WORD.findall(text or "")


def _split_paragraph(par: str, abbreviations) -> list[str]:
    out, start = [], 0
    for m in _END.finditer(par):
        before = par[start:m.start(1)]
        last = re.search(r"(\S+)$", before)
        token = last.group(1).lower().strip("\"'([") if last else ""
        if m.group(1) == ".":
            if token in abbreviations or (len(token) == 1 and token.isalpha()):
                continue  # abréviation ou initiale : pas une fin de phrase
        following = par[m.end(2):m.end(2) + 1]
        if following and following.islower():
            continue  # la phrase continue en minuscule
        out.append(par[start:m.end(1)].strip())
        start = m.end(2)
    rest = par[start:].strip()
    if rest:
        out.append(rest)
    return out


def sentences(text: str, mode: str = "prose", abbreviations=ABBREVIATIONS) -> list[str]:
    """Découpe en phrases.

    mode 'prose' : on coupe sur . ! ? … en évitant les abréviations et les initiales.
    mode 'verse' : chaque ligne est une unité (chants, hira gasy).
    """
    lines = [ln.strip() for ln in (text or "").split("\n") if ln.strip()]
    if mode == "verse":
        return lines
    out = []
    for ln in lines:
        out.extend(_split_paragraph(ln, abbreviations))
    return out
