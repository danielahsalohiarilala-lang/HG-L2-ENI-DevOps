"""Tests hors ligne : réseau simulé (httpx.MockTransport) et base SQLite en mémoire.
Les tables sont créées à partir des modèles SQLAlchemy de l'API."""
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))        # apps/ai
sys.path.append(str(Path(__file__).resolve().parents[2] / "api"))  # apps/api (modèles), en dernier pour ne pas masquer nos modules


@pytest.fixture
def engine():
    from app.db.base import Base
    from app import models  # noqa: F401

    eng = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(eng)
    with eng.begin() as c:
        c.execute(text("INSERT INTO organisation (id_org, name, slug) VALUES (1, 'Demo', 'demo')"))
        c.execute(text("INSERT INTO source (id_source, name, url, type, license, id_org) VALUES "
                       "(1, 'Wikipédia mg', 'https://mg.wikipedia.org', 'web', 'CC BY-SA 4.0', 1)"))
        c.execute(text("INSERT INTO source (id_source, name, url, type, license, id_org) VALUES "
                       "(2, 'YouTube', 'https://www.youtube.com', 'youtube', 'Licence YouTube', 1)"))
    return eng
