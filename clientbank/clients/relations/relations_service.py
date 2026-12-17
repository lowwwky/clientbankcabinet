from clients.schemas import RelationIn
from clients.service import is_minor
from fastapi import HTTPException, status
from clients.general.client_info_service import get_client
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, and_

from core.models.clients import ClientRelation


async def get_relations(
    session: AsyncSession,
    client_id: UUID,
) -> list[ClientRelation]:
    result = await session.scalars(
        select(ClientRelation).where(
            or_(
                ClientRelation.client_id == client_id,
                ClientRelation.related_client_id == client_id,
            )
        )
    )
    return list(result.all())


async def find_relation(
    session: AsyncSession, client_id: UUID, related_id: UUID
) -> ClientRelation | None:
    return await session.scalar(
        select(ClientRelation).where(
            or_(
                and_(
                    ClientRelation.client_id == client_id,
                    ClientRelation.related_client_id == related_id,
                ),
                and_(
                    ClientRelation.client_id == related_id,
                    ClientRelation.related_client_id == client_id,
                ),
            )
        )
    )


async def add_relations(
    session: AsyncSession, relations: list[ClientRelation]
) -> ClientRelation:
    session.add_all(relations)
    await session.commit()
    await session.refresh(relations[0])
    return relations[0]


async def delete_relations(
    session: AsyncSession, relations: list[ClientRelation]
) -> None:
    for relation in relations:
        await session.delete(relation)
    await session.commit()


async def add_client_relation(
    session: AsyncSession,
    client_id: UUID,
    data: RelationIn,
):
    owner = await get_client(session=session, client_id=client_id)
    other = await get_client(session=session, client_id=data.related_client_id)

    if data.related_client_id == client_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Нельзя добавить связь с собой.",
        )

    owner_minor = is_minor(owner.birth_date)
    other_minor = is_minor(other.birth_date)

    if owner_minor == other_minor:
        raise HTTPException(
            422, "Один из участников должен быть совершеннолетним, другой — младше 18 лет"
        )

    # relation_type описывает роль related-клиента по отношению к owner
    if owner_minor:
        # owner — ребёнок, other — родитель
        relation_type = "Родитель"
        reverse_type = "Ребёнок"
    else:
        # owner — родитель, other — ребёнок
        relation_type = "Ребёнок"
        reverse_type = "Родитель"

    if data.relation_type and data.relation_type != relation_type:
        raise HTTPException(
            422, "Указанный тип связи не соответствует возрасту участников"
        )

    if await find_relation(
        session=session, client_id=client_id, related_id=data.related_client_id
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Такая связь уже существует.",
        )

    relations = [
        ClientRelation(
            client_id=client_id,
            related_client_id=data.related_client_id,
            relation_type=relation_type,
        ),
        ClientRelation(
            client_id=data.related_client_id,
            related_client_id=client_id,
            relation_type=reverse_type,
        ),
    ]
    return await add_relations(session=session, relations=relations)


async def delete_client_relation(
    session: AsyncSession,
    client_id: UUID,
    data: RelationIn,
):
    await get_client(session=session, client_id=client_id)
    await get_client(session=session, client_id=data.related_client_id)

    result = await session.scalars(
        select(ClientRelation).where(
            or_(
                and_(
                    ClientRelation.client_id == client_id,
                    ClientRelation.related_client_id == data.related_client_id,
                ),
                and_(
                    ClientRelation.client_id == data.related_client_id,
                    ClientRelation.related_client_id == client_id,
                ),
            )
        )
    )
    relations = list(result.all())
    if not relations:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Связи не существует."
        )
    await delete_relations(session=session, relations=relations)
    return relations[0]