from uuid import UUID
from fastapi import APIRouter
from core.dependencies import SESSION_DEPENDENCY, CURRENT_CLIENT_ID, Operator
from support.schemas import ChatIn, ChatOut, MessageIn, MessageOut
from . import chats_service as service

router = APIRouter(tags=["Чаты"])


@router.post("/chats/", response_model=ChatOut, status_code=201)
async def create_new_chat(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, data: ChatIn = ChatIn()
):
    return await service.create(session, client_id, data)


@router.get("/chats/", response_model=list[ChatOut])
async def mine(session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID):
    return await service.chats(session, client_id)


@router.get("/chats/{chat_id}/messages", response_model=list[MessageOut])
async def history(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, chat_id: UUID
):
    return await service.history(session, chat_id, client_id)


@router.post("/chats/{chat_id}/messages", response_model=MessageOut, status_code=201)
async def send(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    chat_id: UUID,
    data: MessageIn,
):
    return await service.send(session, chat_id, data, client_id)


@router.get("/employees/chats/", response_model=list[ChatOut])
async def all_chats(session: SESSION_DEPENDENCY, actor: Operator):
    return await service.chats(session, None)


@router.get("/employees/chats/{chat_id}/messages", response_model=list[MessageOut])
async def operator_history(session: SESSION_DEPENDENCY, actor: Operator, chat_id: UUID):
    return await service.history(session, chat_id, None)


@router.post(
    "/employees/chats/{chat_id}/messages", response_model=MessageOut, status_code=201
)
async def reply(
    session: SESSION_DEPENDENCY, actor: Operator, chat_id: UUID, data: MessageIn
):
    return await service.send(session, chat_id, data, actor.id, operator=True)
