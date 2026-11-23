"""Nettoyage et normalisation d'un texte brut.

Principe : on corrige la forme (encodage, espaces, apostrophes, restes de HTML ou de Wikipédia)
sans jamais modifier les mots ni supprimer les signes diacritiques du malgache.
"""
import html
import re
import unicodedata

from preprocessing.tokenize_mg import words

_INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"), None)
# L'apostrophe est essentielle en malgache (tantaran'i, amin'ny) : toutes ses variantes deviennent « ' »
_CHARS = str.maketrans({
    "\u2019": "'", "\u2018": "'", "\u02bc": "'", "\u00b4": "'", "`": "'", "\u2032": "'", "\u02bb": "'",
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u00ab": '"', "\u00bb": '"',
    "\u2013": "-", "\u2014": "-", "\u2011": "-", "\u2212": "-",
})
_TAGS = re.compile(r"<[^>]+>")
_REFS = re.compile(r"\[\d+\]|\[(?:modifier|edit|citation needed|r[ée]f\.? n[ée]cessaire)\]", re.IGNORECASE)
_URLS = re.compile(r"https?://\S+|www\.\S+|\S+@\S+\.\S+")
_SPACES = re.compile(r"[^\S\n]+")


def clean_text(text: str, min_line_words: int = 0) -> str:
    """Retourne le texte nettoyé.

    min_line_words : supprime les lignes ayant moins de N mots (titres, légendes, menus).
    Utiliser 0 ou 1 pour des chants (hira gasy), dont les vers sont courts.
    """
    t = html.unescape(text or "")
    t = _TAGS.sub(" ", t)
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    t = unicodedata.normalize("NFC", t).translate(_INVISIBLE).translate(_CHARS)
    t = "".join(ch for ch in t if ch in "\n\t" or unicodedata.category(ch)[0] != "C")
    t = _REFS.sub("", t)
    t = _URLS.sub("", t)
    lines = []
    for line in t.split("\n"):
        line = _SPACES.sub(" ", line).strip()
        if not any(ch.isalpha() for ch in line):
            lines.append("")  # ligne sans lettre (séparateur, numéro) : vidée, sert de coupure de paragraphe
            continue
        if min_line_words and len(words(line)) < min_line_words:
            lines.append("")
            continue
        lines.append(line)
    t = "\n".join(lines)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()
