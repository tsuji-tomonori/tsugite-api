"""「組織・管理」に属するAPIをまとめる。"""

from fastapi import APIRouter

from . import (
    admin_roles,
    alerts,
    audit,
    catalog_interest,
    directory,
    managed_grants,
    me,
    members,
    metadata,
    metrics,
    profiles,
    stop_reasons,
    unit_lifecycle,
    unit_summaries,
)

router = APIRouter()
router.include_router(admin_roles.router)
router.include_router(alerts.router)
router.include_router(audit.router)
router.include_router(catalog_interest.router)
router.include_router(directory.router)
router.include_router(managed_grants.router)
router.include_router(me.router)
router.include_router(members.router)
router.include_router(metadata.router)
router.include_router(metrics.router)
router.include_router(profiles.router)
router.include_router(stop_reasons.router)
router.include_router(unit_lifecycle.router)
router.include_router(unit_summaries.router)
