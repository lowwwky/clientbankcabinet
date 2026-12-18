from typing import Annotated

from fastapi import APIRouter, Depends, status


from core.dependencies import SESSION_DEPENDENCY

from fastapi import Request, Response
from fastapi.security import OAuth2PasswordRequestForm
from auth import service
from .schemas import ClientRead, RegisterIn
from .service import register_client
from auth.user_manager import UserManager, get_user_manager

router = APIRouter(prefix="/auth", tags=["Авторизация"])


@router.post("/login", status_code=204)
async def login(
    session: SESSION_DEPENDENCY,
    manager: Annotated[UserManager, Depends(get_user_manager)],
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> Response:
    return await service.login(session, manager, form)


@router.post("/refresh", status_code=204)
async def refresh(session: SESSION_DEPENDENCY, request: Request) -> Response:
    return await service.refresh(session, request)


@router.post("/logout", status_code=204)
async def logout(session: SESSION_DEPENDENCY, request: Request) -> Response:
    return await service.logout(session, request)


@router.post(
    "/register", response_model=ClientRead, status_code=status.HTTP_201_CREATED
)
async def register(
    data: RegisterIn,
    session: SESSION_DEPENDENCY,
    user_manager: Annotated[UserManager, Depends(get_user_manager)],
):
    return await register_client(session=session, user_manager=user_manager, data=data)


from .users import current_credential
from .models import ClientCredential
from core.contracts import Identity
from core.http import InternalId


@router.get("/identity", response_model=Identity)
async def identity(user: Annotated[ClientCredential, Depends(current_credential)]):
    return user


@router.delete("/internal/credential", status_code=204, include_in_schema=False)
async def revoke(session: SESSION_DEPENDENCY, client_id: InternalId) -> None:
    await service.remove_credential(session, client_id)
