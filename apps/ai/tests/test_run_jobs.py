import json

import httpx
from sqlalchemy import text

from data import run_jobs, scrape_web
from preprocessing.demo_seed import MG

HTML = "<html><body><h1>Tantara</h1><p>" + MG + "</p></body></html>"


def factory():
    def handler(request):
        u = str(request.url)
        if u.endswith("/robots.txt"):
            return httpx.Response(404)
        if "api.php" in u:
            if request.url.params.get("list") == "search":
                return httpx.Response(200, json={"query": {"search": [{"pageid": 5, "title": "Tantara"}]}})
            return httpx.Response(200, json={"query": {"pages": {"5": {"title": "Tantara", "extract": MG * 2,
                                                                        "fullurl": "https://mg.wikipedia.org/wiki/Tantara"}}}})
        return httpx.Response(200, text=HTML)
    return lambda: scrape_web.make_client(transport=httpx.MockTransport(handler))


def add_job(engine, source_id, params):
    with engine.begin() as c:
        return c.execute(text("INSERT INTO scraping_job (status, params, created_at, id_source) VALUES ('queued', :p, CURRENT_TIMESTAMP, :s)"),
                         {"p": json.dumps(params), "s": source_id}).lastrowid


def job(engine, id_job):
    with engine.connect() as c:
        return c.execute(text("SELECT status, error_message, started_at, finished_at FROM scraping_job WHERE id_job = :i"), {"i": id_job}).one()


def test_queued_web_job_runs_collects_and_cleans(engine):
    j = add_job(engine, 1, {"wiki_query": "tantara", "lang": "mg", "limit": 3})
    s = run_jobs.run_queued(engine, delay=0, web_client_factory=factory(), log=lambda *_: None)
    assert s["jobs"] == 1 and s["done"] == 1 and s["inserted"] == 1
    assert s["processing"]["cleaned"] == 1                                    # le nettoyage a suivi la collecte
    row = job(engine, j)
    assert row.status == "done" and row.started_at and row.finished_at
    with engine.connect() as c:
        assert c.execute(text("SELECT id_job FROM texte_brut")).scalar() == j  # le texte est rattaché au job de l'API
        assert c.execute(text("SELECT COUNT(*) FROM scraping_job")).scalar() == 1   # aucun job en double


def test_job_with_url_params(engine):
    j = add_job(engine, 1, {"urls": ["https://ok.mg/page"]})
    s = run_jobs.run_queued(engine, delay=0, then_process=False, web_client_factory=factory(), log=lambda *_: None)
    assert s["done"] == 1 and job(engine, j).status == "done" and "processing" not in s


def test_invalid_or_unsupported_jobs_fail_without_blocking_others(engine):
    bad_params = add_job(engine, 1, {})
    invalid_url = add_job(engine, 1, {"urls": ["x"]})
    with engine.begin() as c:
        c.execute(text("UPDATE source SET type = 'pdf' WHERE id_source = 2"))
    pdf = add_job(engine, 2, {"urls": ["x"]})
    good = add_job(engine, 1, {"urls": ["https://ok.mg/page"]})
    s = run_jobs.run_queued(engine, delay=0, then_process=False, web_client_factory=factory(), log=lambda *_: None)
    assert s["jobs"] == 4 and s["failed"] == 3 and s["done"] == 1           # paramètres vides, adresse invalide et pdf échouent
    assert job(engine, bad_params).status == "failed" and "insuffisants" in job(engine, bad_params).error_message
    assert job(engine, pdf).status == "failed" and job(engine, invalid_url).status == "failed"
    assert job(engine, invalid_url).error_message                              # le motif est conservé
    assert job(engine, good).status == "done"


def test_source_without_license_fails_job_cleanly(engine):
    with engine.begin() as c:
        c.execute(text("UPDATE source SET license = '' WHERE id_source = 1"))
    j = add_job(engine, 1, {"urls": ["https://ok.mg/page"]})
    s = run_jobs.run_queued(engine, delay=0, then_process=False, web_client_factory=factory(), log=lambda *_: None)
    assert s["failed"] == 1 and job(engine, j).status == "failed" and "licence" in job(engine, j).error_message


def test_only_queued_jobs_are_run(engine):
    j = add_job(engine, 1, {"urls": ["https://ok.mg/page"]})
    with engine.begin() as c:
        c.execute(text("UPDATE scraping_job SET status = 'done' WHERE id_job = :i"), {"i": j})
    assert run_jobs.run_queued(engine, delay=0, web_client_factory=factory(), log=lambda *_: None)["jobs"] == 0
