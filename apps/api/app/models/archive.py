"""Collecte, nettoyage, validation et corpus."""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (JSON, DateTime, Enum, ForeignKey, Index, Numeric, String, Text,
                        UniqueConstraint, func)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, LongText, UBigInt, UInt

SOURCE_TYPES = ("web", "youtube", "pdf", "manual")
JOB_STATUS = ("queued", "running", "done", "failed")
MEDIA_TYPES = ("text", "audio", "video", "pdf")
RAW_STATUS = ("pending", "cleaned", "rejected")
CLEAN_STATUS = ("ready_for_review", "validated", "rejected")
REVIEW_ACTIONS = ("validate", "reject", "comment")
GENRES = ("tantara", "hira_gasy")
ACCESS_LEVELS = ("public", "restricted", "private")


class Source(Base):
    __tablename__ = "source"
    __table_args__ = (UniqueConstraint("id_org", "url", name="uq_source_org_url"),)

    id_source: Mapped[int] = mapped_column(UInt, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(150))
    url: Mapped[str] = mapped_column(String(500))
    type: Mapped[str] = mapped_column(Enum(*SOURCE_TYPES, name="source_type"))
    license: Mapped[str] = mapped_column(String(100))
    id_org: Mapped[int] = mapped_column(UInt, ForeignKey("organisation.id_org"))

    org: Mapped["Organisation"] = relationship(back_populates="sources")  # noqa: F821
    raw_texts: Mapped[list["RawText"]] = relationship(back_populates="source")


class ScrapingJob(Base):
    __tablename__ = "scraping_job"

    id_job: Mapped[int] = mapped_column(UInt, primary_key=True, autoincrement=True)
    status: Mapped[str] = mapped_column(Enum(*JOB_STATUS, name="job_status"), default="queued", server_default="queued")
    params: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    id_user: Mapped[int | None] = mapped_column(UInt, ForeignKey("utilisateur.id_user", ondelete="SET NULL"), nullable=True)
    id_source: Mapped[int] = mapped_column(UInt, ForeignKey("source.id_source"), index=True)

    source: Mapped[Source] = relationship()


class RawText(Base):
    __tablename__ = "texte_brut"
    __table_args__ = (
        Index("ix_brut_status_source", "status", "id_source"),
        UniqueConstraint("id_source", "origin_url", name="uq_brut_source_url"),
    )

    id_raw: Mapped[int] = mapped_column(UInt, primary_key=True, autoincrement=True)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content: Mapped[str] = mapped_column(LongText)
    language: Mapped[str] = mapped_column(String(2))
    creator: Mapped[str | None] = mapped_column(String(200), nullable=True)
    region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    date_origin: Mapped[str | None] = mapped_column(String(50), nullable=True)
    origin_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    media_type: Mapped[str] = mapped_column(Enum(*MEDIA_TYPES, name="media_type"), default="text", server_default="text")
    collected_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    status: Mapped[str] = mapped_column(Enum(*RAW_STATUS, name="raw_status"), default="pending", server_default="pending")
    reject_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    id_source: Mapped[int] = mapped_column(UInt, ForeignKey("source.id_source"))
    id_job: Mapped[int | None] = mapped_column(UInt, ForeignKey("scraping_job.id_job", ondelete="SET NULL"), nullable=True, index=True)

    source: Mapped[Source] = relationship(back_populates="raw_texts")
    media_files: Mapped[list["MediaFile"]] = relationship(back_populates="raw_text", cascade="all, delete-orphan")
    cleaned: Mapped["CleanedText | None"] = relationship(back_populates="raw", uselist=False)


class MediaFile(Base):
    __tablename__ = "fichier_media"

    id_media: Mapped[int] = mapped_column(UInt, primary_key=True, autoincrement=True)
    media_type: Mapped[str] = mapped_column(Enum("audio", "video", "pdf", name="media_file_type"))
    path: Mapped[str] = mapped_column(String(500))
    mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(UBigInt, nullable=True)
    duration_s: Mapped[int | None] = mapped_column(UInt, nullable=True)
    checksum: Mapped[str] = mapped_column(String(64))
    id_raw: Mapped[int] = mapped_column(UInt, ForeignKey("texte_brut.id_raw", ondelete="CASCADE"), index=True)

    raw_text: Mapped[RawText] = relationship(back_populates="media_files")


class CleanedText(Base):
    __tablename__ = "texte_nettoye"
    __table_args__ = (Index("ix_nettoye_status_date", "status", "created_at"),)

    id_cleaned: Mapped[int] = mapped_column(UInt, primary_key=True, autoincrement=True)
    content: Mapped[str] = mapped_column(LongText)
    word_count: Mapped[int] = mapped_column(UInt)
    quality_score: Mapped[Decimal | None] = mapped_column(Numeric(3, 2), nullable=True)
    dedupe_hash: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(Enum(*CLEAN_STATUS, name="clean_status"), default="ready_for_review", server_default="ready_for_review")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    id_raw: Mapped[int] = mapped_column(UInt, ForeignKey("texte_brut.id_raw"), unique=True)

    raw: Mapped[RawText] = relationship(back_populates="cleaned")
    reviews: Mapped[list["Review"]] = relationship(back_populates="cleaned")
    corpus: Mapped["Corpus | None"] = relationship(back_populates="cleaned", uselist=False)


class Review(Base):
    __tablename__ = "revue"

    id_review: Mapped[int] = mapped_column(UInt, primary_key=True, autoincrement=True)
    action: Mapped[str] = mapped_column(Enum(*REVIEW_ACTIONS, name="review_action"))
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    id_user: Mapped[int] = mapped_column(UInt, ForeignKey("utilisateur.id_user"), index=True)
    id_cleaned: Mapped[int] = mapped_column(UInt, ForeignKey("texte_nettoye.id_cleaned"), index=True)

    cleaned: Mapped[CleanedText] = relationship(back_populates="reviews")
    user: Mapped["User"] = relationship()  # noqa: F821


class Corpus(Base):
    __tablename__ = "corpus"
    __table_args__ = (Index("ix_corpus_genre_access", "genre", "access_level"),)

    id_corpus: Mapped[int] = mapped_column(UInt, primary_key=True, autoincrement=True)
    genre: Mapped[str] = mapped_column(Enum(*GENRES, name="genre"))
    access_level: Mapped[str] = mapped_column(Enum(*ACCESS_LEVELS, name="access_level"), default="restricted", server_default="restricted")
    validated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    version: Mapped[int] = mapped_column(UInt, default=1, server_default="1")
    id_cleaned: Mapped[int] = mapped_column(UInt, ForeignKey("texte_nettoye.id_cleaned"), unique=True)

    cleaned: Mapped[CleanedText] = relationship(back_populates="corpus")
    revisions: Mapped[list["CorpusRevision"]] = relationship(back_populates="corpus")


class CorpusRevision(Base):
    __tablename__ = "corpus_revision"

    id_revision: Mapped[int] = mapped_column(UInt, primary_key=True, autoincrement=True)
    content: Mapped[str] = mapped_column(LongText)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    id_corpus: Mapped[int] = mapped_column(UInt, ForeignKey("corpus.id_corpus"), index=True)
    id_user: Mapped[int] = mapped_column(UInt, ForeignKey("utilisateur.id_user"))

    corpus: Mapped[Corpus] = relationship(back_populates="revisions")
