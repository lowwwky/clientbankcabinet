from typing import Annotated

from fastapi import APIRouter, Depends, status


from core.dependencies import SESSION_DEPENDENCY

from .backend import authentication_backend
from .schemas import ClientRead, RegisterIn
from .service import register_client
from .user_manager import UserManager, get_user_manager
from .users import fastapi_users

router = APIRouter(prefix="/auth", tags=["Авторизация"])
router.include_router(fastapi_users.get_auth_router(authentication_backend))


@router.post(
    "/register", response_model=ClientRead, status_code=status.HTTP_201_CREATED
)
async def register(
    data: RegisterIn,
    session: SESSION_DEPENDENCY,
    user_manager: Annotated[UserManager, Depends(get_user_manager)],
):
    return await register_client(session=session, user_manager=user_manager, data=data)
