from fastapi import APIRouter, status

from clients.schemas import ClientOut, ContactsUpdate, UpdateAvatar
from clients.service import update_client, remove_client
from core.dependencies import SESSION_DEPENDENCY, CURRENT_CLIENT_ID
from clients.models import Client
from typing import Annotated
from fastapi import Depends, HTTPException


async def get_current_client(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID
) -> Client:
    person = await session.get(Client, client_id)
    if not person:
        raise HTTPException(401, "Профиль не найден")
    return person


CurrentClient = Annotated[Client, Depends(get_current_client)]

router = APIRouter(
    prefix="/me",
    tags=[
        "Информация о клиенте",
    ],
)


@router.get("/info/", response_model=ClientOut)
async def get_client_info(
    client: CurrentClient,
):
    return client


@router.patch("/update/", response_model=ClientOut)
async def update_client_info(
    session: SESSION_DEPENDENCY,
    client: CurrentClient,
    data: ContactsUpdate,
):
    return await update_client(
        session=session, client=client, update_data=data.model_dump(exclude_unset=True)
    )


@router.patch("/photo/update/", response_model=ClientOut)
async def update_client_avatar(
    session: SESSION_DEPENDENCY,
    client: CurrentClient,
    data: UpdateAvatar,
):
    return await update_client(
        session=session, client=client, update_data=data.model_dump(mode="json")
    )


@router.delete("/delete", status_code=status.HTTP_204_NO_CONTENT)
async def delete_client_info(
    session: SESSION_DEPENDENCY,
    client: CurrentClient,
) -> None:
    await remove_client(session=session, client=client)


@router.delete("/photo/", response_model=ClientOut)
async def delete_avatar(session: SESSION_DEPENDENCY, client: CurrentClient):
    return await update_client(session, client, {"avatar_url": None})
