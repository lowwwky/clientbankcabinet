from fastapi import APIRouter

from .clients_requests.requests_router import router as requests_router

router = APIRouter(prefix="/support", tags=["Поддержка"])
router.include_router(requests_router)

from .employees.employees_router import router as employees_router

router.include_router(employees_router)

from .chat.chats_router import router as chat_router

router.include_router(chat_router)
