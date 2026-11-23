"""Fonctions de texte utilisées par l'API (comptage de mots, empreinte).

Elles reproduisent celles du pipeline de prétraitement (apps/ai/preprocessing) : un test automatique vérifie
qu'elles donnent les mêmes résultats, pour qu'un texte corrigé garde une empreinte cohérente.
"""
import hashlib
import re
import unicodedata

_WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*|\d+(?:[.,]\d+)*")


def words(text: str) -> list[str]:
    return _WORD.findall(text or "")


def normalize_for_hash(text: str) -> str:
    return " ".join(words(unicodedata.normalize("NFC", text).casefold()))


def content_hash(text: str) -> str:
    return hashlib.sha256(normalize_for_hash(text).encode("utf-8")).hexdigest()
