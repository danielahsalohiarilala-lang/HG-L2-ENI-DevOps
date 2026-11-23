from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Genre = Literal["tantara", "hira_gasy"]
Access = Literal["public", "restricted", "private"]


class SourceBrief(BaseModel):
    id_source: int
    name: str
    url: str
    license: str


class QueueItem(BaseModel):
    id_cleaned: int
    title: str | None
    word_count: int
    quality_score: float | None
    source: str
    created_at: datetime


class ReviewOut(BaseModel):
    id_review: int
    action: str
    comment: str | None
    created_at: datetime
    reviewer: str


class ReviewDetail(BaseModel):
    id_cleaned: int
    id_raw: int
    status: str
    title: str | None
    content: str
    word_count: int
    quality_score: float | None
    language: str
    creator: str | None
    region: str | None
    date_origin: str | None
    origin_url: str | None
    source: SourceBrief
    reviews: list[ReviewOut]


class ContentUpdate(BaseModel):
    content: str = Field(min_length=20)


class Decision(BaseModel):
    action: Literal["validate", "reject", "comment"]
    comment: str | None = Field(default=None, max_length=5000)
    genre: Genre | None = None
    access_level: Access = "restricted"

    @model_validator(mode="after")
    def _rules(self):
        text = (self.comment or "").strip()
        if self.action == "reject" and not text:
            raise ValueError("Un commentaire est obligatoire pour rejeter un texte (RG15)")
        if self.action == "comment" and not text:
            raise ValueError("Le commentaire est vide")
        if self.action == "validate" and self.genre is None:
            raise ValueError("Le genre (tantara ou hira_gasy) est obligatoire pour valider")
        return self


class DecisionOut(BaseModel):
    id_review: int
    status: str
    id_corpus: int | None = None
