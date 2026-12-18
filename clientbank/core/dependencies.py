from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException
from core.session import SESSION_DEPENDENCY
from core.contracts import Identity, UserRole
from core.config import settings
from core.http import call, internal_id
from fastapi import Request


async def current_credential(request: Request) -> Identity:
    token = request.cookies.get(settings.auth.cookie_name)
    if not token:
        raise HTTPException(401, "Требуется вход")
    return Identity.model_validate(await call("auth", "/auth/identity", cookie=token))


Credential = Annotated[Identity, Depends(current_credential)]


async def get_current_client_id(request: Request) -> UUID:
    if "x-bank-internal" in request.headers:
        return await internal_id(request)
    return (await current_credential(request)).client_id


async def require_admin(credential: Credential) -> Identity:
    if not credential.is_admin:
        raise HTTPException(403, "Нужны права администратора")
    return credential


async def require_operator(credential: Credential) -> Identity:
    if not credential.is_admin and credential.role != UserRole.SUPPORT_OPERATOR:
        raise HTTPException(403, "Нужны права оператора поддержки")
    return credential


async def require_bank_employee(credential: Credential) -> Identity:
    if not credential.is_admin and credential.role != UserRole.BANK_EMPLOYEE:
        raise HTTPException(403, "Нужны права сотрудника банка")
    return credential


CURRENT_CLIENT_ID = Annotated[UUID, Depends(get_current_client_id)]
Admin = Annotated[Identity, Depends(require_admin)]
Operator = Annotated[Identity, Depends(require_operator)]
