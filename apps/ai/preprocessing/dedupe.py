"""Détection des doublons : exacts (empreinte SHA-256) et quasi-doublons (similarité de Jaccard)."""
import hashlib
import unicodedata
from collections.abc import Iterable

from preprocessing.tokenize_mg import words

SHINGLE_SIZE = 4       # taille des séquences de mots comparées (4 : sensible aux petites modifications)
NEAR_THRESHOLD = 0.80  # similarité de Jaccard à partir de laquelle deux textes sont des quasi-doublons


def normalize_for_hash(text: str) -> str:
    """Forme canonique : minuscules, ponctuation et espaces ignorés. Deux mises en forme d'un même texte coïncident."""
    return " ".join(words(unicodedata.normalize("NFC", text).casefold()))


def content_hash(text: str) -> str:
    return hashlib.sha256(normalize_for_hash(text).encode("utf-8")).hexdigest()


def shingles(text: str, k: int = SHINGLE_SIZE) -> set[str]:
    toks = normalize_for_hash(text).split()
    if not toks:
        return set()
    if len(toks) < k:
        return {" ".join(toks)}
    return {" ".join(toks[i:i + k]) for i in range(len(toks) - k + 1)}


def jaccard(a: set[str], b: set[str]) -> float:
    union = len(a | b)
    return len(a & b) / union if union else 0.0


def find_near_duplicate(text: str, existing: Iterable[tuple[int, str]],
                        threshold: float = NEAR_THRESHOLD) -> tuple[int, float] | None:
    """Cherche parmi (id, contenu) un texte dont la similarité dépasse le seuil. Retourne (id, similarité)."""
    mine = shingles(text)
    best: tuple[int, float] | None = None
    for ident, other in existing:
        score = jaccard(mine, shingles(other))
        if score >= threshold and (best is None or score > best[1]):
            best = (ident, score)
    return best
