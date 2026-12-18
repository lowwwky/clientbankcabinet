from fastapi import APIRouter

from clients.documents.documents_router import router as documents_router
from clients.general.client_info_router import router as client_info_router
from clients.relations.relations_router import router as relations_router

router = APIRouter(prefix="/clients", tags=["Клиенты"])
router.include_router(documents_router)
router.include_router(client_info_router)
router.include_router(relations_router)


from core.http import InternalId
from core.session import SESSION_DEPENDENCY
from clients import service
from clients.schemas import ProfileIn


@router.post("/internal/profile", status_code=204, include_in_schema=False)
async def provision(
    session: SESSION_DEPENDENCY, client_id: InternalId, data: ProfileIn
) -> None:
    await service.provision(session, client_id, data)


@router.delete("/internal/profile", status_code=204, include_in_schema=False)
async def undo(session: SESSION_DEPENDENCY, client_id: InternalId) -> None:
    await service.undo(session, client_id)
