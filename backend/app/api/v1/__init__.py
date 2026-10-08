from fastapi import APIRouter

from app.api.v1 import (
    auth,
    health,
    invitations,
    jira,
    me,
    members,
    orgs,
    projects,
    reports,
    sync,
    tags,
    tasks,
    time_entries,
)

api_router = APIRouter(prefix="/api/v1")
for module in (
    health,
    auth,
    me,
    orgs,
    members,
    invitations,
    projects,
    tasks,
    tags,
    time_entries,
    sync,
    jira,
    reports,
):
    api_router.include_router(module.router)
