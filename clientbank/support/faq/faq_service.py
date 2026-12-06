from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import Faq


async def category_faq(
        session: AsyncSession,
        category: str,

) -> list[Faq]:
    result = await session.scalars(
        select(Faq)
        .where(Faq.category == category)
    )
    return list(result.all())


async def get_all_answers(
        session: AsyncSession,
) -> list[Faq]:
    result = await session.scalars(
        select(Faq)
    )
    return list(result.all())
