"""管理機能のルーターを集約する。"""

from app.authorization.boundary import portal_access
from fastapi import APIRouter, Depends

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
router.include_router(browser_session.router)
router.include_router(credentials.token_router)
for feature in (
    admin_roles,
    alerts,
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
    router.include_router(feature.router, dependencies=[Depends(portal_access)])
