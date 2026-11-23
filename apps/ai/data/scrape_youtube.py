"""Collecte de métadonnées et de sous-titres YouTube (la vidéo n'est PAS téléchargée).

Exemple (dans Docker) :
  docker compose run --rm ai python -m data.scrape_youtube --source-id 2 --url "https://www.youtube.com/watch?v=XXXX"

Ce qui est enregistré : titre, chaîne, date, lien d'origine, et le texte des sous-titres s'ils existent
(sinon la description). Vérifiez les droits de chaque vidéo avant toute réutilisation du contenu.
"""
import argparse
import os
import re
import sys
import time

import httpx

from common import db


def vtt_to_text(vtt: str) -> str:
    """Convertit un fichier de sous-titres WebVTT en texte brut sans horodatage ni répétitions."""
    lines, last = [], None
    for raw in vtt.splitlines():
        line = raw.strip()
        if (not line or line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")) or "-->" in line
                or re.fullmatch(r"\d+", line)):
            continue
        line = re.sub(r"<[^>]+>", "", line).strip()
        if line and line != last:
            lines.append(line)
            last = line
    return " ".join(lines)


def pick_subtitle_url(info: dict, langs: list[str]) -> tuple[str, str] | None:
    """Cherche une piste de sous-titres au format vtt : d'abord manuelle, puis automatique."""
    for key in ("subtitles", "automatic_captions"):
        tracks = info.get(key) or {}
        for lang in langs:
            for fmt in tracks.get(lang, []):
                if fmt.get("ext") == "vtt" and fmt.get("url"):
                    return lang, fmt["url"]
    return None


def fetch_info(url: str, max_items: int) -> list[dict]:
    import yt_dlp  # import tardif : le module n'est requis que pour la collecte réelle

    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "playlistend": max_items}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    entries = info.get("entries") if info else None
    return [e for e in (entries if entries is not None else [info]) if e]


def build_record(info: dict, subtitle_text: str | None) -> dict:
    d = info.get("upload_date") or ""
    date = f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else None
    return {"title": info.get("title"), "content": (subtitle_text or info.get("description") or "").strip(),
            "creator": info.get("uploader") or info.get("channel"), "date_origin": date,
            "origin_url": info.get("webpage_url") or info.get("original_url"), "has_subtitles": bool(subtitle_text)}


def run(engine, client: httpx.Client, *, source_id: int, urls: list[str], langs: list[str], max_items: int,
        delay: float, language: str, dry_run: bool, fetch=fetch_info, log=print, job_id: int | None = None) -> dict:
    stats = {"inserted": 0, "duplicates": 0, "empty": 0, "with_subtitles": 0, "failed": 0}
    with engine.begin() as conn:
        if db.get_source(conn, source_id) is None:
            raise SystemExit(f"Source {source_id} introuvable : exécutez d'abord le seed.")
        if dry_run:
            job_id = None
        elif job_id is not None:
            db.start_job(conn, job_id)
        else:
            job_id = db.create_job(conn, source_id, {"urls": urls, "langs": langs})
    last_error = None
    for n, url in enumerate(urls):
        try:
            for info in fetch(url, max_items):
                if n and delay:
                    time.sleep(delay)
                sub = pick_subtitle_url(info, langs)
                text = None
                if sub:
                    r = client.get(sub[1])
                    r.raise_for_status()
                    text = vtt_to_text(r.text)
                rec = build_record(info, text)
                if not rec["content"] or not rec["origin_url"]:
                    stats["empty"] += 1
                    log(f"[vide] {rec['title']}")
                    continue
                stats["with_subtitles"] += int(rec["has_subtitles"])
                if dry_run:
                    stats["inserted"] += 1
                    log(f"[simulation] {rec['title']}")
                    continue
                with engine.begin() as conn:
                    new_id = db.insert_raw_text(conn, id_source=source_id, id_job=job_id, title=rec["title"],
                                                content=rec["content"], language=language, origin_url=rec["origin_url"],
                                                media_type="video", creator=rec["creator"], date_origin=rec["date_origin"])
                if new_id is None:
                    stats["duplicates"] += 1
                else:
                    stats["inserted"] += 1
                    log(f"[ajouté #{new_id}] {rec['title']}")
        except Exception as exc:  # noqa: BLE001
            stats["failed"] += 1
            last_error = f"{type(exc).__name__}: {exc}"
            log(f"[erreur] {url} : {last_error}")
    if job_id is not None:
        failed_all = stats["failed"] > 0 and stats["inserted"] == 0 and stats["duplicates"] == 0
        with engine.begin() as conn:
            db.finish_job(conn, job_id, "failed" if failed_all else "done", last_error)
    return stats


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Collecte de métadonnées et sous-titres YouTube.")
    ap.add_argument("--source-id", type=int, required=True)
    ap.add_argument("--url", action="append", required=True, help="URL d'une vidéo ou d'une playlist")
    ap.add_argument("--langs", default="mg,fr", help="Langues de sous-titres, par ordre de préférence")
    ap.add_argument("--max-items", type=int, default=10)
    ap.add_argument("--delay", type=float, default=float(os.getenv("SCRAPER_DELAY_SECONDS", "2")))
    ap.add_argument("--language", default="mg")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    stats = run(db.get_engine(), httpx.Client(timeout=20.0), source_id=a.source_id, urls=a.url,
                langs=a.langs.split(","), max_items=a.max_items, delay=a.delay, language=a.language, dry_run=a.dry_run)
    print("Résumé :", stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
