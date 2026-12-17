from uuid import UUID
from fastapi import APIRouter
from core.dependencies import SESSION_DEPENDENCY, CURRENT_CLIENT_ID, Staff
from faq import service
from faq.schemas import FaqIn, FaqOut, Vote

router = APIRouter(prefix="/faq", tags=["Частые вопросы"])


@router.get("", response_model=list[FaqOut])
async def questions(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    category: str | None = None,
    q: str | None = None,
):
    return await service.list_faq(session, category, q)


@router.get("/{faq_id}", response_model=FaqOut)
async def question(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, faq_id: UUID
):
    return await service.get_faq(session, faq_id)


@router.post("", response_model=FaqOut, status_code=201)
async def create(session: SESSION_DEPENDENCY, staff: Staff, data: FaqIn):
    return await service.save(session, data)


@router.put("/{faq_id}", response_model=FaqOut)
async def replace(session: SESSION_DEPENDENCY, staff: Staff, faq_id: UUID, data: FaqIn):
    return await service.save(session, data, faq_id)


@router.delete("/{faq_id}", status_code=204)
async def delete(session: SESSION_DEPENDENCY, staff: Staff, faq_id: UUID) -> None:
    await service.remove(session, faq_id)


@router.put("/{faq_id}/vote", response_model=Vote)
async def vote(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, faq_id: UUID, data: Vote
):
    return await service.vote(session, faq_id, client_id, data)
