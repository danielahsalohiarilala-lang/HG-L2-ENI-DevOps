"""Détection simple de la langue par fréquence des mots-outils (malgache, français, anglais)."""
from preprocessing.lexicon import EN_STOPWORDS, FR_STOPWORDS, MG_STOPWORDS
from preprocessing.tokenize_mg import words

MIN_TOKENS = 10      # en dessous, le texte est trop court pour conclure
MIN_RATIO = 0.08     # part minimale de mots-outils pour décider
MARGIN = 1.3         # la meilleure langue doit dépasser la deuxième d'au moins 30 %


def stopword_ratios(tokens: list[str]) -> dict[str, float]:
    n = len(tokens) or 1
    low = [t.lower() for t in tokens]
    return {"mg": sum(t in MG_STOPWORDS for t in low) / n,
            "fr": sum(t in FR_STOPWORDS for t in low) / n,
            "en": sum(t in EN_STOPWORDS for t in low) / n}


def detect_language(text_or_tokens) -> tuple[str, dict[str, float]]:
    """Retourne (langue, ratios) avec langue dans {'mg', 'fr', 'en', 'unknown'}."""
    tokens = words(text_or_tokens) if isinstance(text_or_tokens, str) else list(text_or_tokens)
    ratios = stopword_ratios(tokens)
    if len(tokens) < MIN_TOKENS:
        return "unknown", ratios
    ranked = sorted(ratios.items(), key=lambda kv: kv[1], reverse=True)
    (best, r1), (_, r2) = ranked[0], ranked[1]
    if r1 < MIN_RATIO or (r2 > 0 and r1 < MARGIN * r2):
        return "unknown", ratios
    return best, ratios
