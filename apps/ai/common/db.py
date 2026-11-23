"""Accès à la base pour les scripts de collecte (SQLAlchemy Core, connexion synchrone)."""
import json
import os
from datetime import datetime, timezone
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def build_url() -> str:
    """URL de connexion lue dans l'environnement (variables MYSQL_* du fichier .env)."""
    if os.getenv("DATABASE_URL_SYNC"):
        return os.environ["DATABASE_URL_SYNC"]
    user = os.getenv("MYSQL_USER", "tantara")
    pwd = quote_plus(os.getenv("MYSQL_PASSWORD", "change_me"))
    host = os.getenv("MYSQL_HOST", "mysql")
    port = os.getenv("MYSQL_PORT", "3306")
    db = os.getenv("MYSQL_DATABASE", "tantara")
    return f"mysql+pymysql://{user}:{pwd}@{host}:{port}/{db}?charset=utf8mb4"


def get_engine(url: str | None = None) -> Engine:
    return create_engine(url or build_url(), pool_pre_ping=True)


def get_source(conn: Connection, id_source: int):
    return conn.execute(text("SELECT id_source, name, url, type, license FROM source WHERE id_source = :i"),
                        {"i": id_source}).first()


def create_job(conn: Connection, id_source: int, params: dict) -> int:
    now = _now()
    res = conn.execute(
        text("INSERT INTO scraping_job (status, params, created_at, started_at, id_source) "
             "VALUES ('running', :p, :n, :n, :s)"),
        {"p": json.dumps(params, ensure_ascii=False), "n": now, "s": id_source})
    return int(res.lastrowid)


def start_job(conn: Connection, id_job: int) -> None:
    """Passe un job déjà créé (par l'API) à l'état « en cours »."""
    conn.execute(text("UPDATE scraping_job SET status = 'running', started_at = :n WHERE id_job = :j"),
                 {"n": _now(), "j": id_job})


def finish_job(conn: Connection, id_job: int, status: str, error: str | None = None) -> None:
    conn.execute(text("UPDATE scraping_job SET status = :st, error_message = :e, finished_at = :n WHERE id_job = :j"),
                 {"st": status, "e": error, "n": _now(), "j": id_job})


def raw_text_exists(conn: Connection, id_source: int, origin_url: str) -> bool:
    return conn.execute(text("SELECT 1 FROM texte_brut WHERE id_source = :s AND origin_url = :u"),
                        {"s": id_source, "u": origin_url}).first() is not None


def insert_raw_text(conn: Connection, *, id_source: int, id_job: int | None, title: str | None, content: str,
                    language: str, origin_url: str, media_type: str = "text", creator: str | None = None,
                    region: str | None = None, date_origin: str | None = None) -> int | None:
    """Insère un texte brut (statut pending). Retourne None si l'URL existe déjà pour cette source."""
    if raw_text_exists(conn, id_source, origin_url):
        return None
    res = conn.execute(
        text("INSERT INTO texte_brut (title, content, language, creator, region, date_origin, origin_url, "
             "media_type, collected_at, status, id_source, id_job) VALUES (:title, :content, :lang, :creator, "
             ":region, :dorig, :url, :mt, :now, 'pending', :src, :job)"),
        {"title": (title or "")[:255] or None, "content": content, "lang": language, "creator": creator,
         "region": region, "dorig": date_origin, "url": origin_url[:500], "mt": media_type,
         "now": _now(), "src": id_source, "job": id_job})
    return int(res.lastrowid)


# ----------------------------------------------------------------------------------------------
# Fonctions du pipeline de prétraitement (phase 2)
# ----------------------------------------------------------------------------------------------
def fetch_pending_raw(conn: Connection, limit: int = 100, source_id: int | None = None):
    """Textes bruts en attente (statut pending), avec l'organisation de leur source."""
    sql = ("SELECT tb.id_raw, tb.title, tb.content, tb.language, tb.id_source, s.id_org "
           "FROM texte_brut tb JOIN source s ON s.id_source = tb.id_source WHERE tb.status = 'pending'")
    params: dict = {"lim": limit}
    if source_id is not None:
        sql += " AND tb.id_source = :src"
        params["src"] = source_id
    sql += " ORDER BY tb.id_raw LIMIT :lim"
    return conn.execute(text(sql), params).fetchall()


def find_exact_duplicate(conn: Connection, id_org: int, dedupe_hash: str) -> int | None:
    """Texte nettoyé de la même organisation ayant la même empreinte (règle RG16)."""
    row = conn.execute(
        text("SELECT tn.id_cleaned FROM texte_nettoye tn "
             "JOIN texte_brut tb ON tb.id_raw = tn.id_raw JOIN source s ON s.id_source = tb.id_source "
             "WHERE s.id_org = :org AND tn.dedupe_hash = :h AND tn.status <> 'rejected' LIMIT 1"),
        {"org": id_org, "h": dedupe_hash}).first()
    return int(row[0]) if row else None


def similar_length_candidates(conn: Connection, id_org: int, word_count: int, tolerance: float = 0.3):
    """Textes nettoyés de l'organisation dont la longueur est proche (candidats aux quasi-doublons)."""
    lo, hi = int(word_count * (1 - tolerance)), int(word_count * (1 + tolerance)) + 1
    rows = conn.execute(
        text("SELECT tn.id_cleaned, tn.content FROM texte_nettoye tn "
             "JOIN texte_brut tb ON tb.id_raw = tn.id_raw JOIN source s ON s.id_source = tb.id_source "
             "WHERE s.id_org = :org AND tn.status <> 'rejected' AND tn.word_count BETWEEN :lo AND :hi"),
        {"org": id_org, "lo": lo, "hi": hi}).fetchall()
    return [(int(r[0]), r[1]) for r in rows]


def insert_cleaned(conn: Connection, *, id_raw: int, content: str, word_count: int, quality_score: float,
                   dedupe_hash: str) -> int:
    res = conn.execute(
        text("INSERT INTO texte_nettoye (content, word_count, quality_score, dedupe_hash, status, created_at, id_raw) "
             "VALUES (:c, :w, :q, :h, 'ready_for_review', :n, :r)"),
        {"c": content, "w": word_count, "q": round(quality_score, 2), "h": dedupe_hash, "n": _now(), "r": id_raw})
    return int(res.lastrowid)


def mark_raw(conn: Connection, id_raw: int, status: str, reason: str | None = None) -> None:
    conn.execute(text("UPDATE texte_brut SET status = :s, reject_reason = :r WHERE id_raw = :i"),
                 {"s": status, "r": (reason or None) and reason[:255], "i": id_raw})


def audit(conn: Connection, action: str, entity: str, entity_id: int, meta: dict | None = None) -> None:
    """Trace une action automatique (id_user NULL = système), règle RG12."""
    conn.execute(
        text("INSERT INTO audit_log (action, entity, entity_id, meta, created_at, id_user) "
             "VALUES (:a, :e, :i, :m, :n, NULL)"),
        {"a": action, "e": entity, "i": entity_id, "m": json.dumps(meta or {}, ensure_ascii=False), "n": _now()})
