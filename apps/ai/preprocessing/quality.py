"""Score de qualité heuristique (entre 0 et 1) d'un texte malgache nettoyé.

Ce score sert à PRIORISER la relecture, pas à décider seul. Il combine six critères dont les poids
sont fixés au départ et seront calibrés avec les décisions des relecteurs (phase d'évaluation).
"""
import math
import unicodedata

from preprocessing.language import stopword_ratios
from preprocessing.lexicon import MG_LETTERS
from preprocessing.tokenize_mg import sentences, words

WEIGHTS = {"language": 0.30, "letters": 0.20, "diversity": 0.15, "length": 0.15, "structure": 0.10, "clean_chars": 0.10}


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def letters_validity(text: str) -> float:
    """Part des lettres appartenant à l'alphabet malgache (accents ignorés)."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    ok = sum(unicodedata.normalize("NFD", c)[0].lower() in MG_LETTERS for c in letters)
    return ok / len(letters)


def score_text(text: str, mode: str = "prose") -> dict:
    """Retourne {'score': float, 'components': {...}, 'words': int}."""
    toks = words(text)
    n = len(toks)
    if n == 0:
        return {"score": 0.0, "components": {k: 0.0 for k in WEIGHTS}, "words": 0}
    ratios = stopword_ratios(toks)
    lang = _clamp(ratios["mg"] / 0.15)                      # 15 % de mots-outils malgaches = score plein
    valid = letters_validity(text)
    letters = _clamp((valid - 0.85) / (0.97 - 0.85))        # 85 % de lettres valides = 0, 97 % = 1
    types = len({t.lower() for t in toks})
    diversity = _clamp((types / math.sqrt(n)) / 6.0)        # richesse lexicale (type-token normalisé)
    length = _clamp(n / 80.0)                               # 80 mots = longueur suffisante
    sents = sentences(text, mode=mode)
    avg = n / max(len(sents), 1)
    structure = 1.0 if 2 <= avg <= 80 else 0.3              # phrases ni vides ni interminables
    non_space = [c for c in text if not c.isspace()]
    noise = sum(not (c.isalpha() or c in ".,;:!?'\"-()") for c in non_space) / max(len(non_space), 1)
    clean_chars = _clamp(1.0 - noise * 5)                   # chiffres, symboles et débris pénalisés
    comps = {"language": lang, "letters": letters, "diversity": diversity, "length": length,
             "structure": structure, "clean_chars": clean_chars}
    score = sum(WEIGHTS[k] * v for k, v in comps.items())
    return {"score": round(_clamp(score), 2), "components": {k: round(v, 2) for k, v in comps.items()}, "words": n}
