from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


def audit(session: AsyncSession, user_id: int | None, action: str, entity: str, entity_id: int,
          meta: dict | None = None) -> None:
    """Ajoute une ligne au journal d'audit (RG12). Elle est enregistrée avec la transaction en cours."""
    session.add(AuditLog(id_user=user_id, action=action, entity=entity, entity_id=entity_id, meta=meta or {}))
