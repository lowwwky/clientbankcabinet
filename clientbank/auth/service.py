import secrets
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from fastapi import Request, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import delete
from auth.backend import cookie_transport, get_jwt_strategy
from core.config import settings
from auth.models import RefreshSession
from fastapi_users.exceptions import UserAlreadyExists
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from auth.schemas import RegisterIn, ClientCreate
from auth.user_manager import UserManager
from auth.models import ClientCredential
from core.http import call
from uuid import UUID, uuid4


async def register_client(
    session: AsyncSession,
    user_manager: UserManager,
    data: RegisterIn,
) -> ClientCredential:
    client_id = uuid4()
    await call(
        "clients",
        "/clients/internal/profile",
        owner=client_id,
        method="POST",
        data=data.model_dump(mode="json", exclude={"password"}),
    )
    try:
        return await user_manager.create(
            ClientCreate(email=data.email, password=data.password, client_id=client_id),
            safe=True,
        )
    except (UserAlreadyExists, IntegrityError):
        await session.rollback()
        await call(
            "clients", "/clients/internal/profile", method="DELETE", owner=client_id
        )
        raise HTTPException(400, "Такая почта уже зарегистрирована")


async def remove_credential(session: AsyncSession, client_id: UUID) -> None:
    await session.execute(
        delete(ClientCredential).where(ClientCredential.client_id == client_id)
    )
    await session.commit()


REFRESH_COOKIE = "bank_refresh"


def digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()


async def issue(session: AsyncSession, user: ClientCredential) -> Response:
    token = secrets.token_urlsafe(48)
    ttl = settings.auth.refresh_seconds
    now = datetime.now(timezone.utc)
    await session.execute(
        delete(RefreshSession)
        .where(RefreshSession.expires_at <= now)
        .execution_options(synchronize_session=False)
    )
    session.add(
        RefreshSession(
            digest=digest(token),
            credential_id=user.id,
            expires_at=now + timedelta(seconds=ttl),
        )
    )
    response = await cookie_transport.get_login_response(
        await get_jwt_strategy().write_token(user)
    )
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        max_age=ttl,
        path="/auth",
        httponly=True,
        secure=settings.auth.cookie_secure,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    await session.commit()
    return response


async def login(
    session: AsyncSession, manager: UserManager, form: OAuth2PasswordRequestForm
) -> Response:
    user = await manager.authenticate(form)
    if not user or not user.is_active:
        raise HTTPException(400, "Неверные данные для входа")
    return await issue(session, user)


async def consume(session: AsyncSession, request: Request) -> ClientCredential:
    token = request.cookies.get(REFRESH_COOKIE, "")
    # Одновременные запросы не могут дважды использовать одну сессию.
    credential_id = await session.scalar(
        delete(RefreshSession)
        .where(
            RefreshSession.digest == digest(token),
            RefreshSession.expires_at > datetime.now(timezone.utc),
        )
        .returning(RefreshSession.credential_id)
    )
    user = await session.get(ClientCredential, credential_id) if credential_id else None
    if not user or not user.is_active:
        raise HTTPException(401, "Сессия истекла или недействительна")
    return user


async def refresh(session: AsyncSession, request: Request) -> Response:
    return await issue(session, await consume(session, request))


async def logout(session: AsyncSession, request: Request) -> Response:
    await consume(session, request)
    await session.commit()
    response = await cookie_transport.get_logout_response()
    response.delete_cookie(
        REFRESH_COOKIE,
        path="/auth",
        httponly=True,
        secure=settings.auth.cookie_secure,
        samesite="strict",
    )
    return response
