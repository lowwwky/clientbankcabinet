from uuid import UUID

from fastapi import Depends
from fastapi_users import BaseUserManager, UUIDIDMixin
from typing import Annotated

from core.dependencies import SESSION_DEPENDENCY
from core.models import ClientCredential

async def get_users_db(session: SESSION_DEPENDENCY):
    yield ClientCredential.get_db(session=session)

class UserManager(UUIDIDMixin,BaseUserManager[ClientCredential, UUID]):
    ...

async def get_user_manager(users_db=Depends(get_users_db)):
    yield UserManager(users_db)