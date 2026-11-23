"""Worker : exécute les collectes mises en file d'attente par l'API (jobs au statut queued).

  docker compose run --rm ai python -m data.run_jobs              (exécute les jobs puis nettoie les textes)
  docker compose run --rm ai python -m data.run_jobs --no-process (sans lancer le nettoyage)

Paramètres lus dans le job (champ params) :
  web      : {"wiki_query": "tantara", "lang": "mg", "limit": 10}  ou  {"urls": ["https://..."]}
  youtube  : {"urls": ["https://www.youtube.com/watch?v=..."], "langs": ["mg", "fr"], "max_items": 5}
"""
import argparse
import json
import os
import sys

import httpx
from sqlalchemy import text

from common import db
from data import scrape_web, scrape_youtube


def _params(raw) -> dict:
    if isinstance(raw, dict):
        return raw
    try:
        return json.loads(raw) if raw else {}
    except (TypeError, ValueError):
        return {}


def run_queued(engine, *, limit: int = 10, then_process: bool = True, delay: float | None = None,
               web_client_factory=scrape_web.make_client, log=print) -> dict:
    delay = float(os.getenv("SCRAPER_DELAY_SECONDS", "2")) if delay is None else delay
    with engine.connect() as conn:
        jobs = conn.execute(
            text("SELECT j.id_job, j.params, s.id_source, s.type FROM scraping_job j "
                 "JOIN source s ON s.id_source = j.id_source WHERE j.status = 'queued' ORDER BY j.id_job LIMIT :n"),
            {"n": limit}).fetchall()
    summary = {"jobs": len(jobs), "done": 0, "failed": 0, "inserted": 0}
    for job in jobs:
        p = _params(job.params)
        log(f"[job #{job.id_job}] source {job.id_source} ({job.type})")
        try:
            if job.type == "web" and (p.get("urls") or p.get("wiki_query")):
                stats = scrape_web.run(engine, web_client_factory(), source_id=job.id_source, urls=list(p.get("urls", [])),
                                       wiki_query=p.get("wiki_query"), lang=p.get("lang", "mg"),
                                       limit=int(p.get("limit", 10)), delay=delay, language=p.get("language", "mg"),
                                       min_chars=int(p.get("min_chars", 200)), dry_run=False, log=log, job_id=job.id_job)
            elif job.type == "youtube" and p.get("urls"):
                stats = scrape_youtube.run(engine, httpx.Client(timeout=20.0), source_id=job.id_source, urls=list(p["urls"]),
                                           langs=list(p.get("langs", ["mg", "fr"])), max_items=int(p.get("max_items", 5)),
                                           delay=delay, language=p.get("language", "mg"), dry_run=False, log=log,
                                           job_id=job.id_job)
            else:
                raise ValueError("Paramètres insuffisants ou type de source non pris en charge (web et youtube seulement)")
            summary["inserted"] += stats["inserted"]
            summary["done" if stats["failed"] == 0 or stats["inserted"] else "failed"] += 1
        except (Exception, SystemExit) as exc:  # noqa: BLE001 - un job en échec ne doit pas bloquer les suivants
            summary["failed"] += 1
            log(f"[job #{job.id_job}] échec : {exc}")
            with engine.begin() as conn:
                db.finish_job(conn, job.id_job, "failed", str(exc)[:1000])
    if then_process and summary["inserted"]:
        from preprocessing import process
        summary["processing"] = process.run(engine, log=log)
    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Exécute les jobs de collecte en attente.")
    ap.add_argument("--limit", type=int, default=10, help="Nombre maximal de jobs à exécuter")
    ap.add_argument("--no-process", action="store_true", help="Ne pas lancer le nettoyage après la collecte")
    a = ap.parse_args(argv)
    print("Résumé :", run_queued(db.get_engine(), limit=a.limit, then_process=not a.no_process))
    return 0


if __name__ == "__main__":
    sys.exit(main())
