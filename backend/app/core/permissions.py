"""Role checks. Ranking: owner > admin > manager > member.

- member: own time entries; can create tasks and tags.
- manager: + projects and team-wide reports.
- admin / owner: + members and invitations. Only an owner can grant or change "owner".
"""

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends

from app.core.deps import current_membership
from app.core.errors import Forbidden
from app.models import Membership, Role


def ensure_role(membership: Membership, minimum: Role) -> None:
    if not membership.has_role(minimum):
        raise Forbidden("Your role does not allow this action")


def require_role(minimum: Role) -> Callable[[Membership], Awaitable[Membership]]:
    async def dependency(
        membership: Annotated[Membership, Depends(current_membership)],
    ) -> Membership:
        ensure_role(membership, minimum)
        return membership

    return dependency


ManagerMembership = Annotated[Membership, Depends(require_role(Role.MANAGER))]
AdminMembership = Annotated[Membership, Depends(require_role(Role.ADMIN))]
