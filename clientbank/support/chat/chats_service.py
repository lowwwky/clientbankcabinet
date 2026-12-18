from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from support.models import Chat
from support.models import Message
from support.service import get_own_request
from support.schemas import ChatIn, MessageIn, MessageOut


async def create(session: AsyncSession, client_id: UUID, data: ChatIn) -> Chat:
    if data.request_id:
        await get_own_request(session, client_id, data.request_id)
    chat = Chat(client_id=client_id, request_id=data.request_id)
    session.add(chat)
    await session.commit()
    return chat


async def chats(session: AsyncSession, client_id: UUID | None):
    query = select(Chat)
    if client_id is not None:
        query = query.where(Chat.client_id == client_id)
    return (await session.scalars(query.order_by(Chat.created_at.desc()))).all()


async def get_chat(
    session: AsyncSession, chat_id: UUID, client_id: UUID | None
) -> Chat:
    chat = await session.get(Chat, chat_id)
    if not chat or (client_id is not None and chat.client_id != client_id):
        raise HTTPException(404, "Чат не найден")
    return chat


def as_message(chat: Chat, message: Message) -> MessageOut:
    return MessageOut(
        message_id=message.message_id,
        chat_id=chat.chat_id,
        sender=message.sender,
        sender_role="client" if message.sender == chat.client_id else "operator",
        text=message.text,
        sent_at=message.sent_at,
    )


async def history(session: AsyncSession, chat_id: UUID, client_id: UUID | None):
    chat = await get_chat(session, chat_id, client_id)
    messages = await session.scalars(
        select(Message)
        .where(Message.chat_id == chat_id)
        .order_by(Message.sent_at, Message.message_id)
    )
    return [as_message(chat, m) for m in messages]


async def send(
    session: AsyncSession,
    chat_id: UUID,
    data: MessageIn,
    sender: UUID,
    *,
    operator: bool = False
):
    chat = await get_chat(session, chat_id, None if operator else sender)
    message = Message(chat_id=chat_id, sender=sender, text=data.text)
    session.add(message)
    await session.commit()
    return as_message(chat, message)
