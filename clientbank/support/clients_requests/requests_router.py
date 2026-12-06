from uuid import UUID
from fastapi import APIRouter, status

from core.dependencies import SESSION_DEPENDENCY
from support.schemas import RequestOut, RequestIn, RequestUpdate
from .requests_service import list_requests, open_request, update_request, close_request

router = APIRouter(prefix="/{client_id}/requests", tags=["Запросы в поддержку"])

# TODO: после авторизации брать client_id из токена, убрать из префикса

@router.get("/all/", response_model=list[RequestOut])
async def get_all_clients_requests(
        session: SESSION_DEPENDENCY,
        client_id: UUID
):
    return await list_requests(session=session, client_id=client_id)


@router.post("/open/", response_model=RequestOut, status_code=status.HTTP_201_CREATED)
async def open_clients_request(
        session: SESSION_DEPENDENCY,
        client_id: UUID,
        data: RequestIn,
):
    return await open_request(session=session, client_id=client_id, data=data)


@router.patch("/{request_id}/update/", response_model=RequestOut)
async def update_clients_request(
        session: SESSION_DEPENDENCY,
        client_id: UUID,
        request_id: UUID,
        data: RequestUpdate,
):
    return await update_request(session=session, client_id=client_id, request_id=request_id, update_data=data)


@router.post("/{request_id}/close/", response_model=RequestOut)
async def close_clients_request(
        session: SESSION_DEPENDENCY,
        client_id: UUID,
        request_id: UUID
):
    return await close_request(session=session, client_id=client_id, request_id=request_id)
