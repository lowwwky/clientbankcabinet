from uuid import UUID
from fastapi import HTTPException
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import Faq
from core.models.support import FaqVote
from faq.schemas import FaqIn, Vote


async def list_faq(
    session: AsyncSession, category: str | None = None, q: str | None = None
):
    query = select(Faq)
    if category is not None:
        query = query.where(Faq.category == category)
    if q:
        query = query.where(
            or_(
                Faq.question.icontains(q, autoescape=True),
                Faq.answer.icontains(q, autoescape=True),
            )
        )
    return (await session.scalars(query.order_by(Faq.question))).all()


async def get_faq(session: AsyncSession, faq_id: UUID, *, lock: bool = False) -> Faq:
    item = await session.get(Faq, faq_id, with_for_update=lock)
    if item is None:
        raise HTTPException(404, "Вопрос не найден")
    return item


async def save(session: AsyncSession, data: FaqIn, faq_id: UUID | None = None) -> Faq:
    item = await get_faq(session, faq_id, lock=True) if faq_id else Faq()
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    session.add(item)
    await session.commit()
    return item


async def remove(session: AsyncSession, faq_id: UUID) -> None:
    await session.delete(await get_faq(session, faq_id, lock=True))
    await session.commit()


async def vote(
    session: AsyncSession, faq_id: UUID, client_id: UUID, data: Vote
) -> Vote:
    await get_faq(session, faq_id, lock=True)
    await session.merge(
        FaqVote(faq_id=faq_id, client_id=client_id, helpful=data.helpful)
    )
    await session.commit()
    return data


async def categories(session: AsyncSession) -> list[str]:
    return list(
        await session.scalars(select(Faq.category).distinct().order_by(Faq.category))
    )
