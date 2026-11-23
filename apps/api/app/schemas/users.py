from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

RoleCode = Literal["reader", "reviewer", "admin"]
Locale = Literal["fr", "mg"]


class UserOut(BaseModel):
    id_user: int
    email: str
    role: str
    locale: str
    is_active: bool
    created_at: datetime


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    role: RoleCode = "reader"
    locale: Locale = "fr"


class UserUpdate(BaseModel):
    role: RoleCode | None = None
    locale: Locale | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=72)
