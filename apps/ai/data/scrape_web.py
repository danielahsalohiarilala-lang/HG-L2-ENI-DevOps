"""Collecte de textes depuis le web (pages HTML ou API de Wikipédia).

Exemples (dans Docker) :
  docker compose run --rm ai python -m data.scrape_web --source-id 1 --wiki-search "tantara" --lang mg --limit 5
  docker compose run --rm ai python -m data.scrape_web --source-id 1 --url https://exemple.mg/page

Bonnes pratiques appliquées : identification du robot (User-Agent), respect de robots.txt,
délai entre les requêtes, aucune donnée enregistrée sans source ni licence (voir table source).
"""
import argparse
import os
import sys
import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

from common import db

DEFAULT_UA = "TantaraSaaSBot/0.1 (projet academique d'archivage culturel)"
NOISE_TAGS = ["script", "style", "nav", "footer", "header", "aside", "form", "noscript"]


def make_client(transport=None) -> httpx.Client:
    ua = os.getenv("SCRAPER_USER_AGENT", DEFAULT_UA)
    return httpx.Client(headers={"User-Agent": ua}, timeout=20.0, follow_redirects=True, transport=transport)


def robots_allowed(client: httpx.Client, url: str) -> bool:
    """True si robots.txt autorise la page. Prudence : toute erreur autre qu'un 404 = refus."""
    parts = urlsplit(url)
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    try:
        r = client.get(robots_url)
    except httpx.HTTPError:
        return False
    if r.status_code == 404:
        return True
    if r.status_code != 200:
        return False
    rp = RobotFileParser()
    rp.parse(r.text.splitlines())
    return rp.can_fetch(client.headers.get("User-Agent", "*"), url)


def extract_text(html: str) -> tuple[str | None, str]:
    """Retourne (titre, texte) à partir d'une page HTML : paragraphes significatifs uniquement."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(NOISE_TAGS):
        tag.decompose()
    h1 = soup.find("h1")
    title = h1.get_text(" ", strip=True) if h1 else (soup.title.get_text(strip=True) if soup.title else None)
    paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
    return title, "\n\n".join(p for p in paragraphs if len(p) >= 40)


def wikipedia_search(client: httpx.Client, lang: str, query: str, limit: int) -> list[dict]:
    r = client.get(f"https://{lang}.wikipedia.org/w/api.php",
                   params={"action": "query", "list": "search", "srsearch": query, "srlimit": limit, "format": "json"})
    r.raise_for_status()
    return r.json().get("query", {}).get("search", [])


def wikipedia_extract(client: httpx.Client, lang: str, pageid: int) -> tuple[str, str, str]:
    """Texte brut d'un article (sans HTML) : (titre, texte, url de la page)."""
    r = client.get(f"https://{lang}.wikipedia.org/w/api.php",
                   params={"action": "query", "prop": "extracts|info", "explaintext": 1, "exsectionformat": "plain",
                           "inprop": "url", "pageids": pageid, "format": "json"})
    r.raise_for_status()
    page = r.json()["query"]["pages"][str(pageid)]
    return page.get("title", ""), page.get("extract", "") or "", page.get("fullurl", "")


def run(engine, client: httpx.Client, *, source_id: int, urls: list[str], wiki_query: str | None, lang: str,
        limit: int, delay: float, language: str, min_chars: int, dry_run: bool, log=print, job_id: int | None = None) -> dict:
    stats = {"inserted": 0, "duplicates": 0, "skipped_short": 0, "blocked_robots": 0, "failed": 0}
    with engine.begin() as conn:
        src = db.get_source(conn, source_id)
        if src is None:
            raise SystemExit(f"Source {source_id} introuvable : exécutez d'abord le seed.")
        if not src.license:
            raise SystemExit("La source n'a pas de licence : collecte refusée (règle RG14).")
        if dry_run:
            job_id = None
        elif job_id is not None:          # job créé par l'API : on le démarre au lieu d'en créer un nouveau
            db.start_job(conn, job_id)
        else:
            job_id = db.create_job(conn, source_id, {"urls": urls, "wiki_query": wiki_query, "lang": lang})

    # Liste des éléments à collecter : (kind, ref)
    items: list[tuple[str, object]] = [("url", u) for u in urls]
    if wiki_query:
        try:
            items += [("wiki", hit["pageid"]) for hit in wikipedia_search(client, lang, wiki_query, limit)]
        except httpx.HTTPError as exc:
            log(f"Recherche Wikipédia impossible : {exc}")
            stats["failed"] += 1

    last_error = None
    for n, (kind, ref) in enumerate(items):
        if n and delay:
            time.sleep(delay)
        try:
            if kind == "url":
                if not robots_allowed(client, ref):
                    stats["blocked_robots"] += 1
                    log(f"[robots.txt] refusé : {ref}")
                    continue
                resp = client.get(ref)
                resp.raise_for_status()
                title, content = extract_text(resp.text)
                origin, creator = ref, None
            else:
                title, content, origin = wikipedia_extract(client, lang, int(ref))
                creator = "Contributeurs de Wikipédia"
            if len(content) < min_chars:
                stats["skipped_short"] += 1
                log(f"[trop court] {title or origin}")
                continue
            if dry_run:
                stats["inserted"] += 1
                log(f"[simulation] {title} ({len(content)} caractères)")
                continue
            with engine.begin() as conn:
                new_id = db.insert_raw_text(conn, id_source=source_id, id_job=job_id, title=title, content=content,
                                            language=language, origin_url=origin, creator=creator)
            if new_id is None:
                stats["duplicates"] += 1
                log(f"[déjà présent] {title}")
            else:
                stats["inserted"] += 1
                log(f"[ajouté #{new_id}] {title} ({len(content)} caractères)")
        except Exception as exc:  # noqa: BLE001 - une page en échec ne doit pas arrêter la collecte
            stats["failed"] += 1
            last_error = f"{type(exc).__name__}: {exc}"
            log(f"[erreur] {ref} : {last_error}")

    if job_id is not None:
        failed_all = stats["failed"] > 0 and stats["inserted"] == 0 and stats["duplicates"] == 0
        with engine.begin() as conn:
            db.finish_job(conn, job_id, "failed" if failed_all else "done", last_error)
    return stats


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Collecte de textes web pour l'archive Tantara.")
    ap.add_argument("--source-id", type=int, required=True, help="Identifiant de la source (table source)")
    ap.add_argument("--url", action="append", default=[], help="URL d'une page (option répétable)")
    ap.add_argument("--wiki-search", help="Mot-clé à chercher sur Wikipédia (API officielle)")
    ap.add_argument("--lang", default="mg", help="Édition de Wikipédia (défaut : mg)")
    ap.add_argument("--limit", type=int, default=10, help="Nombre maximal d'articles Wikipédia")
    ap.add_argument("--delay", type=float, default=float(os.getenv("SCRAPER_DELAY_SECONDS", "2")),
                    help="Pause entre deux requêtes, en secondes")
    ap.add_argument("--language", default="mg", help="Langue à enregistrer (mg ou fr)")
    ap.add_argument("--min-chars", type=int, default=200, help="Taille minimale d'un texte retenu")
    ap.add_argument("--dry-run", action="store_true", help="Simulation : n'écrit rien dans la base")
    a = ap.parse_args(argv)
    if not a.url and not a.wiki_search:
        ap.error("indiquez au moins --url ou --wiki-search")
    stats = run(db.get_engine(), make_client(), source_id=a.source_id, urls=a.url, wiki_query=a.wiki_search,
                lang=a.lang, limit=a.limit, delay=a.delay, language=a.language, min_chars=a.min_chars,
                dry_run=a.dry_run)
    print("Résumé :", stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
