"""Recrée la table audio_vocal avec la nouvelle structure (statut de validation, contenu binaire).

À placer dans apps/api/scripts/migrer_audio.py. Depuis apps/api, avec DATABASE_URL défini :

    python -m scripts.migrer_audio

La table existante est supprimée SEULEMENT si elle est vide (elle n'était utilisée par aucune
fonctionnalité). Si elle contient des lignes, le script s'arrête sans rien modifier.
Le script peut être relancé sans danger.
"""
import asyncio
import sys

from sqlalchemy import inspect, text

from app.db.base import Base
from app.db.session import engine
import app.models  # noqa: F401  (enregistre AudioVocal dans Base.metadata)


async def main() -> None:
    async with engine.begin() as conn:
        existe = await conn.run_sync(lambda c: inspect(c).has_table("audio_vocal"))
        if existe:
            colonnes = await conn.run_sync(lambda c: [col["name"] for col in inspect(c).get_columns("audio_vocal")])
            if "statut" in colonnes:
                print("La table audio_vocal a déjà la nouvelle structure : rien à faire.")
                return
            lignes = (await conn.execute(text("SELECT count(*) FROM audio_vocal"))).scalar()
            if lignes:
                sys.exit(f"audio_vocal contient {lignes} ligne(s) : migration annulée, rien n'a été modifié.")
            await conn.execute(text("DROP TABLE audio_vocal"))
            print("Ancienne table audio_vocal (vide) supprimée.")
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()
    print("Table audio_vocal créée avec la nouvelle structure.")


asyncio.run(main())