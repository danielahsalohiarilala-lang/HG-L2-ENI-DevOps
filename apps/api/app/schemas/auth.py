from pydantic import BaseModel


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class RefreshRequest(BaseModel):
    refresh_token: str


class Me(BaseModel):
    id_user: int
    email: str
    role: str
    locale: str
    id_org: int
    organisation: str
