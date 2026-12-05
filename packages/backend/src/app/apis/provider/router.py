"""「APIを提供する」に属するAPIをまとめる。"""

from fastapi import APIRouter

from . import decide, flow_trial, policies, publish, register, traffic, versions

router = APIRouter()
router.include_router(decide.router)
router.include_router(flow_trial.router)
router.include_router(policies.router)
router.include_router(publish.router)
router.include_router(register.router)
router.include_router(traffic.router)
router.include_router(versions.router)
