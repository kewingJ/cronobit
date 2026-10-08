from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Membership, Organization, User
from app.schemas.auth import MembershipOut, MeOut, MePatch


async def me(session: AsyncSession, user: User) -> MeOut:
    rows = await session.execute(
        select(Membership, Organization.name)
        .join(Organization, Organization.id == Membership.org_id)
        .where(Membership.user_id == user.id, Membership.active.is_(True))
        .order_by(Membership.created_at)
    )
    memberships = [
        MembershipOut(org_id=membership.org_id, org_name=org_name, role=membership.role)
        for membership, org_name in rows
    ]
    return MeOut(
        id=user.id,
        email=user.email,
        name=user.name,
        timezone=user.timezone,
        locale=user.locale,
        theme=user.theme,
        jira_auto_in_progress=bool(user.preferences.get("jira_auto_in_progress")),
        memberships=memberships,
    )


async def update_me(session: AsyncSession, user: User, data: MePatch) -> MeOut:
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    if "jira_auto_in_progress" in changes:
        # New dict so SQLAlchemy notices the JSONB change.
        user.preferences = {
            **user.preferences,
            "jira_auto_in_progress": changes.pop("jira_auto_in_progress"),
        }
    for field, value in changes.items():
        setattr(user, field, value)
    await session.commit()
    return await me(session, user)
