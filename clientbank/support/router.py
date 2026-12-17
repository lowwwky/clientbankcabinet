from fastapi import APIRouter

from .clients_requests.requests_router import router as requests_router
from .faq.faq_router import router as faq_router
from .chat.chats_router import router as chat_router

router = APIRouter(prefix="/support", tags=["Поддержка и чат"])
router.include_router(requests_router)
router.include_router(faq_router)
router.include_router(chat_router)
