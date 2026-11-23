from typing import Literal

from pydantic import BaseModel, Field

SourceType = Literal["web", "youtube", "pdf", "manual"]


class SourceOut(BaseModel):
    id_source: int
    name: str
    url: str
    type: str
    license: str


class SourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    url: str = Field(min_length=3, max_length=500)
    type: SourceType
    license: str = Field(min_length=2, max_length=100, description="Licence obligatoire (règle RG14)")


class SourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    license: str | None = Field(default=None, min_length=2, max_length=100)
