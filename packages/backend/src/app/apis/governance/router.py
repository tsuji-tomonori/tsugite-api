"""管理機能のルーターを集約する。"""

from fastapi import APIRouter

from . import (
    admin_roles,
    alerts,
    browser_session,
    catalog_interest,
    credential_settings,
    credentials,
    directory,
    keys,
    members,
    metadata,
    notifications,
    observability,
    policies,
    profiles,
    unit_lifecycle,
)

router = APIRouter()
for feature in (
    admin_roles,
    alerts,
    browser_session,
    catalog_interest,
    credential_settings,
    credentials,
    directory,
    keys,
    members,
    metadata,
    notifications,
    observability,
    policies,
    profiles,
    unit_lifecycle,
):
    router.include_router(feature.router)
