import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.models import Role
from app.schemas.auth import Email, Password, TokenOut


class OrgIn(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=200)]


class OrgOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    role: Role


class MemberOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    email: str
    role: Role
    active: bool
    joined_at: datetime


class MemberPatch(BaseModel):
    role: Role | None = None
    active: bool | None = None


class InvitationIn(BaseModel):
    email: Email
    role: Role = Role.MEMBER


class InvitationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: Role
    expires_at: datetime
    created_at: datetime


class InvitationCreated(InvitationOut):
    """Only returned on creation: the link cannot be recovered later."""

    link: str


class InvitationPreview(BaseModel):
    org_name: str
    email: str
    role: Role
    expires_at: datetime
    user_exists: bool


class AcceptIn(BaseModel):
    """Needed only when the invited email has no account yet."""

    name: Annotated[str, Field(min_length=1, max_length=200)] | None = None
    password: Password | None = None


class AcceptOut(BaseModel):
    org_id: uuid.UUID
    role: Role
    tokens: TokenOut | None = None
