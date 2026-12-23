"""「タスク」に属するAPIをまとめる。"""

from fastapi import APIRouter

from . import inquiries, notifications, provider_inquiries, requests, task_assignment, tasks

router = APIRouter()
router.include_router(inquiries.router)
router.include_router(notifications.router)
router.include_router(provider_inquiries.router)
router.include_router(requests.router)
router.include_router(task_assignment.router)
router.include_router(tasks.router)
