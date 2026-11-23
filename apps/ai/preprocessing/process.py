"""Pipeline de prétraitement : texte_brut (pending) -> texte_nettoye (ready_for_review) ou rejet motivé.

Exemple (dans Docker) :
  docker compose run --rm ai python -m preprocessing.process --limit 100
  docker compose run --rm ai python -m preprocessing.process --dry-run          (simulation)
  docker compose run --rm ai python -m preprocessing.process --min-line-words 1 (chants : garder les vers courts)

Étapes pour chaque texte : nettoyage -> longueur -> langue -> doublon exact -> quasi-doublon -> score de qualité.
Les rejets sont motivés (colonne reject_reason) et tracés dans audit_log. Un texte de faible qualité n'est
PAS rejeté : il reste en relecture, avec son score, pour que le relecteur décide (MCT, opération OP2).
"""
import argparse
import sys
from collections import Counter

from common import db
from preprocessing import dedupe, language, quality
from preprocessing.clean import clean_text
from preprocessing.tokenize_mg import words


def process_one(conn, row, *, min_words: int, min_quality: float, min_line_words: int, mode: str):
    """Traite un texte brut. Retourne (décision, détail) sans écrire : décision = 'cleaned' ou 'rejected'."""
    cleaned = clean_text(row.content, min_line_words=min_line_words)
    n = len(words(cleaned))
    if n < min_words:
        return "rejected", {"reason": f"texte_trop_court:{n}_mots"}
    detected, ratios = language.detect_language(cleaned)
    expected = (row.language or "mg").lower()
    if detected not in ("unknown", expected):
        return "rejected", {"reason": f"langue_incorrecte:{detected}"}
    h = dedupe.content_hash(cleaned)
    dup = db.find_exact_duplicate(conn, row.id_org, h)
    if dup is not None:
        return "rejected", {"reason": f"doublon_exact:#{dup}"}
    near = dedupe.find_near_duplicate(cleaned, db.similar_length_candidates(conn, row.id_org, n))
    if near is not None:
        return "rejected", {"reason": f"quasi_doublon:#{near[0]}", "similarity": round(near[1], 2)}
    q = quality.score_text(cleaned, mode=mode)
    if q["score"] < min_quality:
        return "rejected", {"reason": f"qualite_insuffisante:{q['score']}"}
    return "cleaned", {"content": cleaned, "words": n, "hash": h, "score": q["score"],
                       "components": q["components"], "language": detected}


def run(engine, *, limit: int = 100, source_id: int | None = None, min_words: int = 20, min_quality: float = 0.0,
        min_line_words: int = 3, mode: str = "prose", dry_run: bool = False, log=print) -> dict:
    stats = {"processed": 0, "cleaned": 0, "rejected": 0, "reasons": Counter()}
    with engine.connect() as conn:
        pending = db.fetch_pending_raw(conn, limit, source_id)
    for row in pending:
        with engine.begin() as conn:
            decision, info = process_one(conn, row, min_words=min_words, min_quality=min_quality,
                                         min_line_words=min_line_words, mode=mode)
            stats["processed"] += 1
            if decision == "cleaned":
                stats["cleaned"] += 1
                if dry_run:
                    log(f"[simulation] #{row.id_raw} -> nettoyé, score {info['score']}, {info['words']} mots")
                    continue
                new_id = db.insert_cleaned(conn, id_raw=row.id_raw, content=info["content"], word_count=info["words"],
                                           quality_score=info["score"], dedupe_hash=info["hash"])
                db.mark_raw(conn, row.id_raw, "cleaned")
                db.audit(conn, "nlp.clean", "texte_brut", row.id_raw,
                         {"id_cleaned": new_id, "score": info["score"], "words": info["words"]})
                log(f"[nettoyé #{row.id_raw} -> #{new_id}] score {info['score']}, {info['words']} mots")
            else:
                stats["rejected"] += 1
                stats["reasons"][info["reason"].split(":")[0]] += 1
                if dry_run:
                    log(f"[simulation] #{row.id_raw} -> rejeté ({info['reason']})")
                    continue
                db.mark_raw(conn, row.id_raw, "rejected", info["reason"])
                db.audit(conn, "nlp.reject", "texte_brut", row.id_raw, info)
                log(f"[rejeté #{row.id_raw}] {info['reason']}")
    stats["reasons"] = dict(stats["reasons"])
    return stats


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Nettoyage, dédoublonnage et score de qualité des textes bruts.")
    ap.add_argument("--limit", type=int, default=100, help="Nombre maximal de textes à traiter")
    ap.add_argument("--source-id", type=int, help="Ne traiter que les textes de cette source")
    ap.add_argument("--min-words", type=int, default=20, help="Longueur minimale en mots (sinon rejet)")
    ap.add_argument("--min-quality", type=float, default=0.0, help="Score minimal (0 = aucun rejet sur la qualité)")
    ap.add_argument("--min-line-words", type=int, default=3,
                    help="Supprime les lignes de moins de N mots (titres). Mettre 1 pour des chants")
    ap.add_argument("--verse", action="store_true", help="Texte versifié (hira gasy) : une ligne = une unité")
    ap.add_argument("--dry-run", action="store_true", help="Simulation : n'écrit rien dans la base")
    a = ap.parse_args(argv)
    stats = run(db.get_engine(), limit=a.limit, source_id=a.source_id, min_words=a.min_words,
                min_quality=a.min_quality, min_line_words=a.min_line_words,
                mode="verse" if a.verse else "prose", dry_run=a.dry_run)
    print("Résumé :", stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
