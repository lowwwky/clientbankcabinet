from uuid import UUID


from fastapi_users import FastAPIUsers

from auth.models import ClientCredential
from .backend import authentication_backend
from .user_manager import get_user_manager

fastapi_users = FastAPIUsers[ClientCredential, UUID](
    get_user_manager,
    [authentication_backend],
)

current_credential = fastapi_users.current_user(active=True)
