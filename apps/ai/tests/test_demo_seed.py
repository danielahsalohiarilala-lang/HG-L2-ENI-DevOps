from sqlalchemy import text

from preprocessing import demo_seed, process

URL = "https://mg.wikipedia.org"   # source présente dans la base de test


def test_demo_seed_process_and_purge(engine):
    assert demo_seed.seed(engine, URL) == 6
    assert demo_seed.seed(engine, URL) == 0                       # idempotent
    stats = process.run(engine, log=lambda *_: None)
    assert stats["cleaned"] == 2 and stats["rejected"] == 4
    assert stats["reasons"] == {"doublon_exact": 1, "quasi_doublon": 1, "langue_incorrecte": 1, "texte_trop_court": 1}
    assert demo_seed.purge(engine) == 6
    with engine.connect() as c:
        for table in ("texte_brut", "texte_nettoye", "audit_log"):
            assert c.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar() == 0
