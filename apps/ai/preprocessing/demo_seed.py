"""Jeu de démonstration pour tester le pipeline de prétraitement et faire des captures d'écran.

  docker compose run --rm ai python -m preprocessing.demo_seed            (ajoute 6 textes de test)
  docker compose run --rm ai python -m preprocessing.process              (les traite)
  docker compose run --rm ai python -m preprocessing.demo_seed --purge    (les supprime ensuite)

ATTENTION : ces textes sont fabriqués pour tester les règles (doublon, langue, longueur). Ce ne sont pas des
textes authentiques du patrimoine malgache : supprimez-les (--purge) avant de constituer le vrai corpus.
"""
import argparse
import sys

from sqlalchemy import text

from common import db

PREFIX = "demo://phase2/"

MG = ("Ny tantaran'i Madagasikara dia mirakitra ny zava-nitranga hatramin'ny andron'ny Andriana ka hatramin'izao. "
      "Ny olona dia nonina tany an-tendrombohitra sy tany amoron-dranomasina ary nanana fombafomba sy fomba "
      "amam-panao maro. Tsy nijanona ny fiainana eto amin'ny nosy fa nitombo ny vahoaka rehefa nandeha ny taona.")
FR = ("Madagascar est une grande île de l'océan Indien qui possède une histoire très riche et une culture "
      "unique dans le monde entier.")
OTHER = ("Ireo vahoaka dia nitaingina sambo hiala tany ivelany ary nandalo ranomasina lavitra be nandritra ny volana "
         "maromaro, ka tonga tany amoron-dranomasina ary nanorina tanàna vaovao. Tsy ela dia nitombo ny isan'ny olona "
         "sy ny fambolena ary ny varotra teo amin'ny faritra.")

# (titre, contenu, résultat attendu)
DEMO = [
    ("Texte propre", MG, "nettoyé"),
    ("Même texte avec balises HTML et références", "<p>" + MG.replace(". ", ".[1] ") + "</p>\nhttps://exemple.mg", "doublon exact"),
    ("Variante d'un seul mot", MG.replace("maro", "betsaka"), "quasi-doublon"),
    ("Texte en français", FR, "langue incorrecte"),
    ("Texte trop court", "Ny tantara fohy.", "trop court"),
    ("Autre texte malgache", OTHER, "nettoyé"),
]


def seed(engine, source_url: str = "manual://depot") -> int:
    with engine.begin() as conn:
        src = conn.execute(text("SELECT id_source FROM source WHERE url = :u"), {"u": source_url}).first()
        if src is None:
            raise SystemExit(f"Source « {source_url} » introuvable : lancez d'abord le seed (scripts.seed).")
        added = 0
        for i, (title, content, _expected) in enumerate(DEMO, 1):
            new = db.insert_raw_text(conn, id_source=int(src[0]), id_job=None, title=title, content=content,
                                     language="mg", origin_url=f"{PREFIX}{i}")
            added += new is not None
    return added


def purge(engine) -> int:
    with engine.begin() as conn:
        ids = [r[0] for r in conn.execute(text("SELECT id_raw FROM texte_brut WHERE origin_url LIKE :p"),
                                          {"p": PREFIX + "%"})]
        for i in ids:
            conn.execute(text("DELETE FROM audit_log WHERE entity = 'texte_brut' AND entity_id = :i"), {"i": i})
            conn.execute(text("DELETE FROM texte_nettoye WHERE id_raw = :i"), {"i": i})
            conn.execute(text("DELETE FROM texte_brut WHERE id_raw = :i"), {"i": i})
    return len(ids)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Textes de démonstration pour la phase 2.")
    ap.add_argument("--purge", action="store_true", help="Supprime les textes de démonstration")
    a = ap.parse_args(argv)
    engine = db.get_engine()
    if a.purge:
        print(f"{purge(engine)} texte(s) de démonstration supprimé(s).")
    else:
        print(f"{seed(engine)} texte(s) de démonstration ajouté(s). Lancez maintenant : python -m preprocessing.process")
    return 0


if __name__ == "__main__":
    sys.exit(main())
