"""Prépare une base PostgreSQL vide (ex. Render) pour Tantara SaaS.

À placer dans apps/api/scripts/init_pg.py, puis, depuis apps/api :

    TARGET_DATABASE_URL="postgresql+asyncpg://USER:MOTDEPASSE@HOTE/BASE?ssl=require" \
        python -m scripts.init_pg

Étapes : tables (modèles SQLAlchemy), rôles, table audio_vocal, vue v_corpus_courant,
trigger texte_brut -> texte_nettoye -> corpus.
Le script peut être relancé sans danger.
"""
import asyncio
import os
import sys

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

URL = os.environ.get("TARGET_DATABASE_URL", "")
if not URL.startswith("postgresql+asyncpg://"):
    sys.exit("TARGET_DATABASE_URL doit commencer par postgresql+asyncpg://")

from app.db.base import Base  # noqa: E402
import app.models  # noqa: E402,F401  (enregistre tous les modèles dans Base.metadata)

# Chaque instruction est exécutée séparément (asyncpg n'accepte pas plusieurs commandes à la fois).
STATEMENTS = [
    # Rôles de référence (le script seed.py en a besoin)
    r"""
    INSERT INTO role (code, libelle) VALUES
      ('reader', 'Lecteur'), ('reviewer', 'Relecteur'), ('admin', 'Administrateur')
    ON CONFLICT (code) DO NOTHING
    """,
    # Table présente dans le schéma MySQL mais absente des modèles
    r"""
    CREATE TABLE IF NOT EXISTS audio_vocal (
      id_audio     SERIAL PRIMARY KEY,
      titre        VARCHAR(255),
      path         VARCHAR(500) NOT NULL,
      mime_type    VARCHAR(100) NOT NULL DEFAULT 'audio/mpeg',
      duration_s   NUMERIC(8,2),
      size_bytes   INTEGER,
      checksum     CHAR(64),
      langue       VARCHAR(5) NOT NULL DEFAULT 'mg',
      source_type  VARCHAR(20) NOT NULL DEFAULT 'synthese'
                   CHECK (source_type IN ('enregistre', 'synthese', 'upload')),
      created_at   TIMESTAMP NOT NULL DEFAULT now(),
      id_corpus    INTEGER REFERENCES corpus (id_corpus) ON DELETE SET NULL,
      id_cleaned   INTEGER REFERENCES texte_nettoye (id_cleaned) ON DELETE SET NULL,
      id_raw       INTEGER REFERENCES texte_brut (id_raw) ON DELETE SET NULL,
      id_user      INTEGER REFERENCES utilisateur (id_user) ON DELETE SET NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_audio_corpus ON audio_vocal (id_corpus)",
    "CREATE INDEX IF NOT EXISTS ix_audio_cleaned ON audio_vocal (id_cleaned)",
    # Vue lue par GET /api/v1/corpus
    r"""
    CREATE OR REPLACE VIEW v_corpus_courant AS
    SELECT c.id_corpus, c.genre, c.access_level, c.validated_at, c.version,
           tn.id_cleaned, tb.id_raw, tb.title, tb.creator, tb.region, tb.language, tb.media_type,
           s.id_source, s.id_org, s.license,
           COALESCE(
             (SELECT cr.content FROM corpus_revision cr
               WHERE cr.id_corpus = c.id_corpus
               ORDER BY cr.created_at DESC, cr.id_revision DESC LIMIT 1),
             tn.content) AS content
    FROM corpus c
    JOIN texte_nettoye tn ON tn.id_cleaned = c.id_cleaned
    JOIN texte_brut tb    ON tb.id_raw = tn.id_raw
    JOIN source s         ON s.id_source = tb.id_source
    """,
    # Trigger : un texte déposé dans texte_brut arrive automatiquement dans le corpus
    r"""
    CREATE OR REPLACE FUNCTION fn_texte_brut_to_corpus() RETURNS trigger AS $$
    DECLARE
      new_cleaned INTEGER;
    BEGIN
      INSERT INTO texte_nettoye (id_raw, content, word_count, dedupe_hash, status)
      VALUES (
        NEW.id_raw,
        NEW.content,
        COALESCE(array_length(regexp_split_to_array(btrim(NEW.content), '\s+'), 1), 0),
        encode(sha256(convert_to(NEW.content, 'UTF8')), 'hex'),
        'validated'
      )
      RETURNING id_cleaned INTO new_cleaned;

      INSERT INTO corpus (genre, access_level, id_cleaned)
      VALUES ('tantara', 'public', new_cleaned);

      RETURN NEW;
    END;
    $$ LANGUAGE plpgsql
    """,
    "DROP TRIGGER IF EXISTS trg_texte_brut_to_corpus ON texte_brut",
    r"""
    CREATE TRIGGER trg_texte_brut_to_corpus
    AFTER INSERT ON texte_brut
    FOR EACH ROW EXECUTE FUNCTION fn_texte_brut_to_corpus()
    """,
]


async def main() -> None:
    engine = create_async_engine(URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        for sql in STATEMENTS:
            await conn.execute(text(sql))
        objets = (await conn.execute(text(
            "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'"))).scalar()
        roles = (await conn.execute(text("SELECT string_agg(code, ', ') FROM role"))).scalar()
        trigger = (await conn.execute(text(
            "SELECT count(*) FROM pg_trigger WHERE tgname = 'trg_texte_brut_to_corpus'"))).scalar()
    await engine.dispose()

    print(f"Tables et vues dans la base : {objets}")
    print(f"Rôles : {roles}")
    print("Trigger texte_brut -> corpus :", "OK" if trigger else "ABSENT")


asyncio.run(main())