from uuid import UUID
from fastapi import APIRouter, status

from core.dependencies import SESSION_DEPENDENCY, CURRENT_CLIENT_ID, Operator
from support.schemas import RequestOut, RequestIn, RequestUpdate, StatusIn
from support.employees.employees_service import change_status
from support.service import (
    list_requests,
    open_request,
    update_request,
    get_own_request,
)

router = APIRouter(prefix="/requests", tags=["Запросы в поддержку"])


@router.get("/all/", response_model=list[RequestOut])
async def get_all_clients_requests(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID
):
    return await list_requests(session=session, client_id=client_id)


@router.post("/open/", response_model=RequestOut, status_code=status.HTTP_201_CREATED)
async def open_clients_request(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    data: RequestIn,
):
    return await open_request(session=session, client_id=client_id, data=data)


@router.patch("/{request_id}/update/", response_model=RequestOut)
async def update_clients_request(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    request_id: UUID,
    data: RequestUpdate,
):
    return await update_request(
        session=session, client_id=client_id, request_id=request_id, update_data=data
    )


@router.get("/{request_id}", response_model=RequestOut)
async def detail(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, request_id: UUID
):
    return await get_own_request(session, client_id, request_id)


@router.patch("/{request_id}/status", response_model=RequestOut)
async def status_change(
    session: SESSION_DEPENDENCY, staff: Operator, request_id: UUID, data: StatusIn
):
    return await change_status(session, request_id, staff, data.status)
