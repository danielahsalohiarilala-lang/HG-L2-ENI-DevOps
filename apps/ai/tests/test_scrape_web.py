import json

import httpx
from sqlalchemy import text

from data import scrape_web

LONG = "Ity ny tantara voalohany momba ny fiainana ao Madagasikara sy ny olona. " * 6
HTML = f"""<html><head><title>Tantara</title></head><body>
<nav><p>Menu de navigation à ignorer absolument pour le test ici</p></nav>
<h1>Ny tantaran'i Madagasikara</h1><p>{LONG}</p><p>court</p><footer><p>Pied de page qui doit être ignoré par le robot</p></footer>
</body></html>"""


def handler(request: httpx.Request) -> httpx.Response:
    u = str(request.url)
    if u.endswith("/robots.txt"):
        if "interdit.mg" in u:
            return httpx.Response(200, text="User-agent: *\nDisallow: /")
        return httpx.Response(404)
    if "api.php" in u:
        p = request.url.params
        if p.get("list") == "search":
            return httpx.Response(200, json={"query": {"search": [{"pageid": 11, "title": "Tantara"}]}})
        return httpx.Response(200, json={"query": {"pages": {"11": {
            "title": "Tantara", "extract": LONG, "fullurl": "https://mg.wikipedia.org/wiki/Tantara"}}}})
    return httpx.Response(200, text=HTML)


def client():
    return scrape_web.make_client(transport=httpx.MockTransport(handler))


def run(engine, **kw):
    base = dict(source_id=1, urls=[], wiki_query=None, lang="mg", limit=5, delay=0, language="mg",
                min_chars=200, dry_run=False, log=lambda *_: None)
    base.update(kw)
    return scrape_web.run(engine, client(), **base)


def test_extract_text_ignores_noise():
    title, content = scrape_web.extract_text(HTML)
    assert title == "Ny tantaran'i Madagasikara"
    assert "Menu de navigation" not in content and "Pied de page" not in content
    assert "court" not in content and "tantara voalohany" in content


def test_robots_blocks_and_allows():
    c = client()
    assert scrape_web.robots_allowed(c, "https://ok.mg/page") is True
    assert scrape_web.robots_allowed(c, "https://interdit.mg/page") is False


def test_url_scrape_inserts_and_is_idempotent(engine):
    s1 = run(engine, urls=["https://ok.mg/page"])
    assert s1["inserted"] == 1
    s2 = run(engine, urls=["https://ok.mg/page"])
    assert s2["inserted"] == 0 and s2["duplicates"] == 1
    with engine.connect() as c:
        row = c.execute(text("SELECT title, status, language, origin_url, id_job FROM texte_brut")).one()
        assert row.status == "pending" and row.language == "mg" and row.id_job is not None
        jobs = c.execute(text("SELECT status FROM scraping_job")).scalars().all()
        assert jobs == ["done", "done"]


def test_robots_blocked_page_not_stored(engine):
    s = run(engine, urls=["https://interdit.mg/page"])
    assert s["blocked_robots"] == 1 and s["inserted"] == 0
    with engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM texte_brut")).scalar() == 0


def test_wikipedia_flow_records_attribution(engine):
    s = run(engine, wiki_query="tantara")
    assert s["inserted"] == 1
    with engine.connect() as c:
        r = c.execute(text("SELECT creator, origin_url FROM texte_brut")).one()
        assert r.creator == "Contributeurs de Wikipédia" and r.origin_url.endswith("/wiki/Tantara")


def test_dry_run_writes_nothing(engine):
    s = run(engine, urls=["https://ok.mg/page"], dry_run=True)
    assert s["inserted"] == 1
    with engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM texte_brut")).scalar() == 0
        assert c.execute(text("SELECT COUNT(*) FROM scraping_job")).scalar() == 0


def test_short_text_skipped(engine):
    s = run(engine, urls=["https://ok.mg/page"], min_chars=100000)
    assert s["skipped_short"] == 1 and s["inserted"] == 0


def test_job_params_are_json(engine):
    run(engine, urls=["https://ok.mg/page"])
    with engine.connect() as c:
        params = c.execute(text("SELECT params FROM scraping_job")).scalar()
        assert json.loads(params)["urls"] == ["https://ok.mg/page"]
