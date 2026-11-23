"""Ressources linguistiques minimales pour le malgache (listes de départ, à enrichir).

Ces listes servent à deux heuristiques : détecter la langue d'un texte et vérifier que ses lettres
appartiennent à l'alphabet malgache. Elles sont volontairement courtes et simples.
À faire valider par un locuteur ou un linguiste avant publication des résultats.
"""

# Mots-outils très fréquents en malgache (articles, conjonctions, pronoms, prépositions, négation...)
MG_STOPWORDS = frozenset({
    "ny", "sy", "dia", "ary", "izay", "ho", "no", "fa", "mba", "ka", "ao", "ireo", "io", "ity", "izy",
    "aho", "ianao", "isika", "izahay", "hianao", "amin", "tamin", "any", "eto", "eo", "tsy", "na",
    "ihany", "koa", "rehefa", "raha", "satria", "noho", "izany", "izao", "iray", "ireto", "anao", "azy",
    "ahy", "hoe", "mihitsy", "mety", "afaka", "tao", "teto", "teo", "ankehitriny", "i", "an",
})

FR_STOPWORDS = frozenset({
    "le", "la", "les", "de", "des", "du", "un", "une", "et", "est", "que", "qui", "dans", "pour", "pas",
    "sur", "au", "aux", "avec", "ce", "cette", "ces", "il", "elle", "ils", "elles", "nous", "vous", "je",
    "ne", "se", "en", "son", "sa", "ses", "par", "plus", "mais", "ou", "où", "été", "sont", "été",
})

EN_STOPWORDS = frozenset({
    "the", "of", "and", "to", "in", "is", "that", "it", "for", "as", "with", "was", "on", "are", "by",
    "this", "be", "from", "at", "or", "have", "not", "which", "were", "has", "had", "his", "her",
})

# Alphabet malgache standard (les lettres c, q, u, w, x n'y figurent pas ; elles signalent un emprunt ou une autre langue)
MG_LETTERS = frozenset("abdefghijklmnoprstvyz")
