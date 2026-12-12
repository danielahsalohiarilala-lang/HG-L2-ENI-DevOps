"""Vocaux déposés par les utilisateurs, publiés seulement après validation d'un administrateur.

À placer dans apps/api/app/models/audio.py.

Le contenu audio est stocké dans la base (colonne binaire) : sur l'offre gratuite de Render,
le disque du conteneur est effacé à chaque déploiement, donc un fichier écrit sur le disque
serait perdu. La taille est limitée à 5 Mo par l'API.
"""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, ForeignKey, Index, LargeBinary, Numeric, String, func
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UInt

# BLOB sous PostgreSQL/SQLite, LONGBLOB sous MySQL (un BLOB MySQL est limité à 64 Ko)
Blob = LargeBinary().with_variant(mysql.LONGBLOB(), "mysql")

AUDIO_STATUTS = ("pending", "validated", "rejected")


class AudioVocal(Base):
    __tablename__ = "audio_vocal"
    __table_args__ = (Index("ix_audio_org_statut", "id_org", "statut"),)

    id_audio: Mapped[int] = mapped_column(UInt, primary_key=True, autoincrement=True)
    titre: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mime_type: Mapped[str] = mapped_column(String(100), default="audio/webm", server_default="audio/webm")
    size_bytes: Mapped[int] = mapped_column(UInt)
    duration_s: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    langue: Mapped[str] = mapped_column(String(5), default="mg", server_default="mg")
    # deferred : le binaire n'est lu que lorsqu'on le demande explicitement
    contenu: Mapped[bytes] = mapped_column(Blob, deferred=True)
    statut: Mapped[str] = mapped_column(Enum(*AUDIO_STATUTS, name="audio_statut"),
                                        default="pending", server_default="pending")
    motif_rejet: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    id_user: Mapped[int] = mapped_column(UInt, ForeignKey("utilisateur.id_user"), index=True)
    id_valideur: Mapped[int | None] = mapped_column(UInt, ForeignKey("utilisateur.id_user"), nullable=True)
    id_org: Mapped[int] = mapped_column(UInt, ForeignKey("organisation.id_org"))
    id_corpus: Mapped[int | None] = mapped_column(UInt, ForeignKey("corpus.id_corpus", ondelete="SET NULL"),
                                                  nullable=True)