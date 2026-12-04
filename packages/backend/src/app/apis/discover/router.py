"""「APIを探す」に属するAPIをまとめる。"""

from fastapi import APIRouter

from . import apply, catalog, chat, detail

router = APIRouter()
router.include_router(apply.router)
router.include_router(catalog.router)
router.include_router(chat.router)
router.include_router(detail.router)
