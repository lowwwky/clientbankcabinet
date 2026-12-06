from fastapi import APIRouter, HTTPException, status

from core.dependencies import SESSION_DEPENDENCY
from ..schemas import FaqOut
from .faq_service import category_faq, get_all_answers

router = APIRouter(prefix="/faq", tags=["FAQ", ])


@router.get("/all/", response_model=list[FaqOut])
async def get_all_faq(
        session: SESSION_DEPENDENCY,
):
    return await get_all_answers(session=session)


@router.get("/{category}/", response_model=list[FaqOut])
async def get_faq_for_category(
        session: SESSION_DEPENDENCY,
        category: str,
):
    faq_list = await category_faq(session=session, category=category)
    if not faq_list:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Категория не найдена",
        )
    return faq_list
