"""「APIを使う」に属するAPIをまとめる。"""

from fastapi import APIRouter

from . import access_logs, credential_settings, credentials, dashboard, keys

router = APIRouter()
router.include_router(access_logs.router)
router.include_router(dashboard.router)
router.include_router(credential_settings.router)
router.include_router(credentials.router)
router.include_router(keys.router)
