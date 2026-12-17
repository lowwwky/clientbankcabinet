from clients.schemas import RelationIn
from fastapi import HTTPException, status
from clients.general.client_info_service import get_client
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.models.clients import ClientRelation


async def get_relations(
    session: AsyncSession,
    client_id: UUID,
) -> list[ClientRelation]:
    result = await session.scalars(
        select(ClientRelation).where(ClientRelation.client_id == client_id)
    )
    return list(result.all())


async def find_relation(
    session: AsyncSession, client_id: UUID, child_id: UUID
) -> ClientRelation | None:
    return await session.scalar(
        select(ClientRelation).where(
            ClientRelation.client_id == client_id,
            ClientRelation.related_client_id == child_id,
        )
    )


async def add_relations(
    session: AsyncSession, relation: ClientRelation
) -> ClientRelation | None:
    session.add(relation)
    await session.commit()
    await session.refresh(relation)
    return relation


async def delete_relations(session: AsyncSession, relation: ClientRelation) -> None:
    await session.delete(relation)
    await session.commit()


async def add_client_relation(
    session: AsyncSession,
    client_id: UUID,
    data: RelationIn,
):
    await get_client(session=session, client_id=client_id)
    await get_client(session=session, client_id=data.related_client_id)
    if data.related_client_id == client_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Нельзя добавить связь с собой.",
        )
    if await find_relation(
        session=session, client_id=client_id, child_id=data.related_client_id
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Такая связь уже существует.",
        )
    relation = ClientRelation(client_id=client_id, **data.model_dump())
    return await add_relations(session=session, relation=relation)


async def delete_client_relation(
    session: AsyncSession,
    client_id: UUID,
    data: RelationIn,
):
    await get_client(session=session, client_id=client_id)
    await get_client(session=session, client_id=data.related_client_id)
    relation = await find_relation(
        session=session, client_id=client_id, child_id=data.related_client_id
    )
    if not relation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Связи не существует."
        )
    await delete_relations(session=session, relation=relation)
    return relation
