from fastapi import APIRouter

from .clients_requests.requests_router import router as requests_router
router = APIRouter(prefix="/support", tags=["Поддержка"])
router.include_router(requests_router)
