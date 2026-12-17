from uuid import UUID
from typing import Annotated

import fastapi_users
from fastapi import Depends
from fastapi_users import FastAPIUsers

from core.models import ClientCredential
from .backend import authentication_backend
from .user_manager import get_user_manager

fastapi_users = FastAPIUsers[ClientCredential, UUID](
    get_user_manager,
    [authentication_backend],
)

current_credential = fastapi_users.current_user(active=True)

async def get_current_client_id(
        credential: Annotated[ClientCredential,Depends(current_credential)],

) -> UUID:
    return credential.client_id

CURRENT_CLIENT_ID = Annotated[UUID,Depends(get_current_client_id)]
