from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import Client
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
    await session.refresh(client, ["credential"])
    credential = client.credential
    await session.delete(credential)
    await session.delete(client)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "Конфликт данных клиента")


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
