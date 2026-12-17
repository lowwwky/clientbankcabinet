from fastapi_users.exceptions import UserAlreadyExists
from psycopg import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from auth.schemas import RegisterIn, ClientCreate
from auth.user_manager import UserManager
from core.models import ClientCredential, Client

async def register_client(
        session: AsyncSession,
        user_manager: UserManager,
        data: RegisterIn,
) -> ClientCredential:
    client = Client(
        last_name=data.last_name,
        first_name=data.first_name,
        middle_name=data.middle_name,
        birth_date=data.birth_date,
        phone=data.phone,
        email=data.email,
    )
    session.add(client)
    try:
        await session.flush()
    except IntegrityError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Такой телефон уже зарегистрирован",
        )
    try:
        return await user_manager.create(
            ClientCreate(
                email=data.email,
                password=data.password,
                client_id=client.client_id
            ),
            safe=True,
        )
    except UserAlreadyExists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Такая почта уже зарегистрирована",
        )
