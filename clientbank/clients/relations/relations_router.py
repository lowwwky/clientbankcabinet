from core.dependencies import SESSION_DEPENDENCY, CURRENT_CLIENT_ID

from fastapi import APIRouter, status

from clients.schemas import RelationOut, RelationIn
from clients.relations import relations_service as service

router = APIRouter(prefix="/relations", tags=["Связи"])


@router.get("/all/", response_model=list[RelationOut])
async def get_client_relations(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
):
    return await service.get_relations(session, client_id)


@router.post("/add/", response_model=RelationOut, status_code=status.HTTP_201_CREATED)
async def add_client_relation(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    data: RelationIn,
):
    return await service.add_client_relation(session, client_id, data)


@router.delete("/delete/", response_model=RelationOut, status_code=status.HTTP_200_OK)
async def delete_client_relation(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    data: RelationIn,
):
    return await service.delete_client_relation(session, client_id, data)
