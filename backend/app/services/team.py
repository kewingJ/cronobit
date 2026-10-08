"""Organizations, members and invitations."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import Conflict, Forbidden, NotFound, Unauthorized, ValidationFailed
from app.core.permissions import ensure_role
from app.core.security import hash_password, hash_token, new_opaque_token
from app.models import ROLE_RANK, Invitation, Membership, Organization, Role, User
from app.schemas.auth import TokenOut
from app.schemas.team import (
    AcceptIn,
    AcceptOut,
    InvitationCreated,
    InvitationIn,
    InvitationOut,
    InvitationPreview,
    MemberOut,
    MemberPatch,
    OrgIn,
    OrgOut,
)
from app.services.auth import issue_tokens, unique_org_slug

INVITATION_TTL = timedelta(days=7)


# Organizations ----------------------------------------------------------------------------


async def list_orgs(session: AsyncSession, user: User) -> list[OrgOut]:
    rows = await session.execute(
        select(Organization, Membership.role)
        .join(Membership, Membership.org_id == Organization.id)
        .where(Membership.user_id == user.id, Membership.active.is_(True))
        .order_by(Organization.name)
    )
    return [OrgOut(id=org.id, name=org.name, slug=org.slug, role=role) for org, role in rows]


async def create_org(session: AsyncSession, user: User, data: OrgIn) -> OrgOut:
    org = Organization(name=data.name, slug=await unique_org_slug(session, data.name))
    session.add(org)
    await session.flush()
    session.add(Membership(org_id=org.id, user_id=user.id, role=Role.OWNER))
    await session.commit()
    return OrgOut(id=org.id, name=org.name, slug=org.slug, role=Role.OWNER)


# Members ----------------------------------------------------------------------------------


def _member_out(membership: Membership, user: User) -> MemberOut:
    return MemberOut(
        id=membership.id,
        user_id=user.id,
        name=user.name,
        email=user.email,
        role=membership.role,
        active=membership.active,
        joined_at=membership.created_at,
    )


async def list_members(session: AsyncSession, membership: Membership) -> list[MemberOut]:
    rows = await session.execute(
        select(Membership, User)
        .join(User, User.id == Membership.user_id)
        .where(Membership.org_id == membership.org_id)
        .order_by(User.name)
    )
    return [_member_out(member, user) for member, user in rows]


async def _active_owner_count(session: AsyncSession, org_id: uuid.UUID) -> int:
    count = await session.scalar(
        select(func.count())
        .select_from(Membership)
        .where(
            Membership.org_id == org_id,
            Membership.role == Role.OWNER,
            Membership.active.is_(True),
        )
    )
    return count or 0


async def update_member(
    session: AsyncSession, actor: Membership, member_id: uuid.UUID, data: MemberPatch
) -> MemberOut:
    ensure_role(actor, Role.ADMIN)
    target = await session.scalar(
        select(Membership).where(Membership.id == member_id, Membership.org_id == actor.org_id)
    )
    if target is None:
        raise NotFound("Member not found")

    touches_owner = target.role == Role.OWNER or data.role == Role.OWNER
    if touches_owner and actor.role != Role.OWNER:
        raise Forbidden(
            "Only an owner can grant or change the owner role",
            details={"reason": "owner_only"},
        )

    demotes_owner = target.role == Role.OWNER and (
        (data.role is not None and data.role != Role.OWNER) or data.active is False
    )
    if demotes_owner and await _active_owner_count(session, actor.org_id) <= 1:
        raise Conflict(
            "The organization needs at least one active owner", details={"reason": "last_owner"}
        )

    if data.role is not None:
        target.role = data.role
    if data.active is not None:
        target.active = data.active
    await session.commit()
    user = await session.get(User, target.user_id)
    assert user is not None
    return _member_out(target, user)


# Invitations ------------------------------------------------------------------------------


def invitation_link(settings: Settings, raw_token: str) -> str:
    return f"{settings.public_url.rstrip('/')}/invite/{raw_token}"


async def create_invitation(
    session: AsyncSession, settings: Settings, actor: Membership, data: InvitationIn
) -> InvitationCreated:
    ensure_role(actor, Role.ADMIN)
    if ROLE_RANK[data.role] > ROLE_RANK[actor.role]:
        raise Forbidden(
            "You cannot invite with a role higher than yours", details={"reason": "role_too_high"}
        )

    existing_member = await session.scalar(
        select(Membership.id)
        .join(User, User.id == Membership.user_id)
        .where(Membership.org_id == actor.org_id, User.email == data.email)
    )
    if existing_member is not None:
        raise Conflict(
            "That person is already a member of the organization",
            details={"reason": "already_member"},
        )

    # A new invitation for the same email replaces any pending one.
    pending = await session.scalars(
        select(Invitation).where(
            Invitation.org_id == actor.org_id,
            Invitation.email == data.email,
            Invitation.accepted_at.is_(None),
        )
    )
    for old in pending:
        await session.delete(old)

    raw, token_hash = new_opaque_token(32)
    invitation = Invitation(
        org_id=actor.org_id,
        email=data.email,
        role=data.role,
        token_hash=token_hash,
        invited_by=actor.user_id,
        expires_at=datetime.now(UTC) + INVITATION_TTL,
    )
    session.add(invitation)
    await session.commit()
    await session.refresh(invitation)
    return InvitationCreated(
        **InvitationOut.model_validate(invitation).model_dump(),
        link=invitation_link(settings, raw),
    )


async def list_invitations(session: AsyncSession, actor: Membership) -> list[InvitationOut]:
    ensure_role(actor, Role.ADMIN)
    rows = await session.scalars(
        select(Invitation)
        .where(Invitation.org_id == actor.org_id, Invitation.accepted_at.is_(None))
        .order_by(Invitation.created_at.desc())
    )
    return [InvitationOut.model_validate(row) for row in rows]


async def revoke_invitation(
    session: AsyncSession, actor: Membership, invitation_id: uuid.UUID
) -> None:
    ensure_role(actor, Role.ADMIN)
    invitation = await session.scalar(
        select(Invitation).where(Invitation.id == invitation_id, Invitation.org_id == actor.org_id)
    )
    if invitation is None:
        raise NotFound("Invitation not found")
    await session.delete(invitation)
    await session.commit()


async def _usable_invitation(session: AsyncSession, raw_token: str) -> Invitation:
    invitation = await session.scalar(
        select(Invitation).where(Invitation.token_hash == hash_token(raw_token)).with_for_update()
    )
    # Same answer for unknown, used and expired tokens: nothing to probe.
    if (
        invitation is None
        or invitation.accepted_at is not None
        or invitation.expires_at <= datetime.now(UTC)
    ):
        raise NotFound("This invitation is invalid or has expired")
    return invitation


async def preview_invitation(session: AsyncSession, raw_token: str) -> InvitationPreview:
    invitation = await _usable_invitation(session, raw_token)
    org = await session.get(Organization, invitation.org_id)
    assert org is not None
    user_exists = await session.scalar(select(User.id).where(User.email == invitation.email))
    return InvitationPreview(
        org_name=org.name,
        email=invitation.email,
        role=invitation.role,
        expires_at=invitation.expires_at,
        user_exists=user_exists is not None,
    )


async def accept_invitation(
    session: AsyncSession,
    settings: Settings,
    raw_token: str,
    data: AcceptIn,
    current_user: User | None,
) -> AcceptOut:
    """Signed-in users accept for their own email; new people create their account here."""
    invitation = await _usable_invitation(session, raw_token)
    tokens: TokenOut | None = None

    if current_user is not None:
        if current_user.email.lower() != invitation.email.lower():
            raise Forbidden(
                "This invitation was sent to a different email address",
                details={"reason": "other_email"},
            )
        user = current_user
    else:
        if await session.scalar(select(User.id).where(User.email == invitation.email)):
            raise Unauthorized("Sign in with that email to accept the invitation")
        if not data.name or not data.password:
            raise ValidationFailed(
                "Name and password are required to create your account",
                details={"reason": "account_fields"},
            )
        user = User(
            email=invitation.email,
            name=data.name,
            password_hash=hash_password(data.password),
            timezone=settings.tz_default,
        )
        session.add(user)
        await session.flush()

    already = await session.scalar(
        select(Membership).where(
            Membership.org_id == invitation.org_id, Membership.user_id == user.id
        )
    )
    if already is not None:
        raise Conflict(
            "You are already a member of this organization", details={"reason": "already_member"}
        )

    session.add(Membership(org_id=invitation.org_id, user_id=user.id, role=invitation.role))
    invitation.accepted_at = datetime.now(UTC)
    await session.flush()

    if current_user is None:
        issued = await issue_tokens(session, settings, user.id)
        tokens = TokenOut(
            access_token=issued.access_token,
            refresh_token=issued.refresh_token,
            expires_in=issued.expires_in,
        )
    await session.commit()
    return AcceptOut(org_id=invitation.org_id, role=invitation.role, tokens=tokens)
