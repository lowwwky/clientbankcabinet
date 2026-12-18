from uuid import UUID
from sqlalchemy import delete
from core.http import call
from clients.schemas import ProfileIn
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from clients.models import Client
from sqlalchemy.exc import IntegrityError


async def update_client(
    session: AsyncSession,
    client: Client,
    update_data: dict,
) -> Client:
    for key, value in update_data.items():
        if value is not None or key == "avatar_url":
            setattr(client, key, value)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "Конфликт данных клиента")
    await session.refresh(client)
    return client


async def remove_client(
    session: AsyncSession,
    client: Client,
) -> None:
    # После разделения схем связанные данные проверяют их владельцы.
    for service, path in (
        ("products", "/products/accounts"),
        ("payments", "/favorites"),
        ("payments", "/recipients/recently"),
        ("support", "/support/requests/all/"),
        ("support", "/support/chats/"),
    ):
        if await call(service, path, owner=client.client_id):
            raise HTTPException(409, "Нельзя удалить профиль с зависимыми записями")
    try:
        await session.delete(client)
        await session.flush()
        await call(
            "auth", "/auth/internal/credential", owner=client.client_id, method="DELETE"
        )
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "Конфликт данных клиента")


async def provision(session: AsyncSession, client_id: UUID, data: ProfileIn) -> None:
    session.add(Client(client_id=client_id, **data.model_dump()))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(400, "Такой телефон уже зарегистрирован")


async def undo(session: AsyncSession, client_id: UUID) -> None:
    await session.execute(delete(Client).where(Client.client_id == client_id))
    await session.commit()


from datetime import date


def is_minor(birth_date: date | None) -> bool:
    today = date.today()
    if not birth_date or birth_date > today:
        raise HTTPException(422, "Укажите корректную дату рождения клиента")
    return (
        today.year
        - birth_date.year
        - ((today.month, today.day) < (birth_date.month, birth_date.day))
        < 18
    )
