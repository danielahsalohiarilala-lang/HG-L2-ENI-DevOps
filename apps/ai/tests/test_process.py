import json

from sqlalchemy import text

from common import db
from preprocessing import process
from preprocessing.demo_seed import FR, MG

NOISY = "<p>" + MG.replace(". ", ".[1] ") + "</p>\nhttps://exemple.mg"
NEAR = MG.replace("maro", "betsaka")


def add(engine, content, *, source=1, lang="mg", url=None, title="T"):
    with engine.begin() as c:
        return db.insert_raw_text(c, id_source=source, id_job=None, title=title, content=content,
                                  language=lang, origin_url=url or f"https://x/{abs(hash(content))}{source}")


def run(engine, **kw):
    return process.run(engine, log=lambda *_: None, **kw)


def rows(engine, sql):
    with engine.connect() as c:
        return c.execute(text(sql)).fetchall()


def test_full_pipeline_decisions(engine):
    ids = {
        "ok": add(engine, MG),
        "noisy_same": add(engine, NOISY),            # même texte une fois nettoyé : doublon exact
        "near": add(engine, NEAR),                   # un mot change : quasi-doublon
        "french": add(engine, FR),
        "short": add(engine, "Ny tantara fohy."),
    }
    stats = run(engine)
    assert stats["processed"] == 5 and stats["cleaned"] == 1 and stats["rejected"] == 4
    assert stats["reasons"] == {"doublon_exact": 1, "quasi_doublon": 1, "langue_incorrecte": 1, "texte_trop_court": 1}
    status = dict(rows(engine, "SELECT id_raw, status FROM texte_brut"))
    assert status[ids["ok"]] == "cleaned" and status[ids["french"]] == "rejected"
    reason = dict(rows(engine, "SELECT id_raw, reject_reason FROM texte_brut"))
    assert reason[ids["french"]] == "langue_incorrecte:fr"
    assert reason[ids["noisy_same"]].startswith("doublon_exact:#")


def test_cleaned_row_content_and_audit(engine):
    add(engine, NOISY)
    run(engine)
    cl = rows(engine, "SELECT content, word_count, quality_score, dedupe_hash, status FROM texte_nettoye")[0]
    assert "<p>" not in cl.content and "[1]" not in cl.content and "https" not in cl.content
    assert cl.status == "ready_for_review" and cl.word_count > 40 and float(cl.quality_score) > 0.8
    assert len(cl.dedupe_hash) == 64
    audits = rows(engine, "SELECT action, id_user, meta FROM audit_log")
    assert [a.action for a in audits] == ["nlp.clean"] and audits[0].id_user is None
    assert json.loads(audits[0].meta)["words"] == cl.word_count


def test_run_is_idempotent(engine):
    add(engine, MG)
    assert run(engine)["processed"] == 1
    assert run(engine)["processed"] == 0               # plus rien en attente
    assert rows(engine, "SELECT COUNT(*) FROM texte_nettoye")[0][0] == 1


def test_duplicates_are_scoped_per_organisation(engine):
    with engine.begin() as c:
        c.execute(text("INSERT INTO organisation (id_org, name, slug) VALUES (2, 'Autre', 'autre')"))
        c.execute(text("INSERT INTO source (id_source, name, url, type, license, id_org) VALUES "
                       "(3, 'S3', 'https://autre.mg', 'web', 'CC BY 4.0', 2)"))
    add(engine, MG, source=1)
    add(engine, MG, source=3)                           # même texte, autre organisation : autorisé (RG16)
    stats = run(engine)
    assert stats["cleaned"] == 2 and stats["rejected"] == 0


def test_dry_run_changes_nothing(engine):
    add(engine, MG)
    stats = run(engine, dry_run=True)
    assert stats["cleaned"] == 1
    assert rows(engine, "SELECT COUNT(*) FROM texte_nettoye")[0][0] == 0
    assert rows(engine, "SELECT status FROM texte_brut")[0][0] == "pending"


def test_min_quality_rejects_low_scores(engine):
    add(engine, MG)
    stats = run(engine, min_quality=0.99)
    assert stats["rejected"] == 1 and "qualite_insuffisante" in stats["reasons"]


def test_stats_collect(engine):
    from preprocessing import stats as st
    add(engine, MG)
    add(engine, FR)
    run(engine)
    s = st.collect(engine)
    assert s["cleaned"] == 1 and s["reject_reasons"] == {"langue_incorrecte": 1}
    assert s["raw_by_status"] == {"cleaned": 1, "rejected": 1}
