"""Statistiques du corpus pour le rapport : volumes, motifs de rejet, longueur et qualité.

  docker compose run --rm ai python -m preprocessing.stats
"""
import sys
from collections import Counter

from sqlalchemy import text

from common import db


def collect(engine) -> dict:
    with engine.connect() as c:
        raw = dict(c.execute(text("SELECT status, COUNT(*) FROM texte_brut GROUP BY status")).fetchall())
        reasons = Counter(r[0].split(":")[0] for r in c.execute(
            text("SELECT reject_reason FROM texte_brut WHERE status = 'rejected' AND reject_reason IS NOT NULL")))
        cleaned = c.execute(text("SELECT word_count, quality_score FROM texte_nettoye")).fetchall()
    words = [int(r[0]) for r in cleaned]
    scores = [float(r[1]) for r in cleaned if r[1] is not None]
    bins = Counter(min(int(s * 10), 9) for s in scores)
    return {"raw_by_status": raw, "reject_reasons": dict(reasons), "cleaned": len(cleaned),
            "total_words": sum(words), "avg_words": round(sum(words) / len(words), 1) if words else 0,
            "avg_quality": round(sum(scores) / len(scores), 2) if scores else 0,
            "quality_bins": {f"{b / 10:.1f}-{(b + 1) / 10:.1f}": bins.get(b, 0) for b in range(10)}}


def main() -> int:
    s = collect(db.get_engine())
    print("Textes bruts par statut :", s["raw_by_status"])
    print("Motifs de rejet         :", s["reject_reasons"])
    print(f"Textes nettoyés         : {s['cleaned']} ({s['total_words']} mots, moyenne {s['avg_words']} mots/texte)")
    print("Qualité moyenne         :", s["avg_quality"])
    print("Répartition des scores  :")
    for k, v in s["quality_bins"].items():
        print(f"  {k} : {'#' * v} {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
