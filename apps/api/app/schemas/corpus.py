from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.review import Access, Genre, SourceBrief


class CorpusItem(BaseModel):
    id_corpus: int
    title: str | None
    genre: str
    access_level: str
    language: str
    region: str | None
    creator: str | None
    source: str
    license: str
    word_count: int
    quality_score: float | None
    version: int
    validated_at: datetime
    excerpt: str


class CorpusDetail(BaseModel):
    id_corpus: int
    title: str | None
    genre: str
    access_level: str
    language: str
    region: str | None
    creator: str | None
    date_origin: str | None
    origin_url: str | None
    content: str
    version: int
    validated_at: datetime
    quality_score: float | None
    source: SourceBrief
    revisions_count: int
    editable: bool


class CorpusUpdate(BaseModel):
    content: str | None = Field(default=None, min_length=20)
    genre: Genre | None = None
    access_level: Access | None = None


class RevisionOut(BaseModel):
    id_revision: int
    created_at: datetime
    author: str
    content: str
