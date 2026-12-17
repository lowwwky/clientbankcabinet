from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException
from core.session import SESSION_DEPENDENCY
from core.users import current_credential
from core.models import Client, ClientCredential

Credential = Annotated[ClientCredential, Depends(current_credential)]


async def get_current_client(
    session: SESSION_DEPENDENCY, credential: Credential
) -> Client:
    client = await session.get(Client, credential.client_id)
    if client is None:
        raise HTTPException(401, "Клиент не найден")
    return client


CurrentClient = Annotated[Client, Depends(get_current_client)]


async def get_current_client_id(client: CurrentClient) -> UUID:
    return client.client_id


from core.models.user import UserRole


async def require_admin(credential: Credential) -> ClientCredential:
    if not credential.is_admin:
        raise HTTPException(403, "Нужны права администратора")
    return credential


async def require_operator(credential: Credential) -> ClientCredential:
    if not credential.is_admin and credential.role != UserRole.SUPPORT_OPERATOR:
        raise HTTPException(403, "Нужны права оператора поддержки")
    return credential


async def require_bank_employee(credential: Credential) -> ClientCredential:
    if not credential.is_admin and credential.role != UserRole.BANK_EMPLOYEE:
        raise HTTPException(403, "Нужны права сотрудника банка")
    return credential


CURRENT_CLIENT_ID = Annotated[UUID, Depends(get_current_client_id)]
Admin = Annotated[ClientCredential, Depends(require_admin)]
Operator = Annotated[ClientCredential, Depends(require_operator)]
