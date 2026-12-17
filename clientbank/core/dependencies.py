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


async def require_staff(credential: Credential) -> ClientCredential:
    if not credential.is_superuser:
        raise HTTPException(403, "Требуются права сотрудника")
    return credential


CURRENT_CLIENT_ID = Annotated[UUID, Depends(get_current_client_id)]
Staff = Annotated[ClientCredential, Depends(require_staff)]
