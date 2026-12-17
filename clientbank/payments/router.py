from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Query, status

from core.dependencies import CURRENT_CLIENT_ID
from core.session import SESSION_DEPENDENCY
from payments import service
from payments.schemas import (
    FavoriteIn,
    FavoriteOut,
    OperationOut,
    OperationStatusOut,
    PaymentIn,
    RecentOut,
    SummaryOut,
    TopupIn,
    TransferIn,
    TransferOut,
)

router = APIRouter(tags=["Платежи и переводы"])


@router.post(
    "/transfers",
    response_model=TransferOut,
    status_code=status.HTTP_201_CREATED,
    description="Перевод между своими счетами или через учебную заглушку внешнего шлюза. Не выполняет реальные платежи.",
)
async def transfer(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, data: TransferIn
):
    return await service.transfer(session, client_id, data)


@router.post(
    "/payments",
    response_model=OperationOut,
    status_code=status.HTTP_201_CREATED,
    description="Учебная оплата получателю с собственного счёта или карты.",
)
async def pay(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, data: PaymentIn
):
    return await service.pay(session, client_id, data)


@router.post(
    "/topups",
    response_model=OperationOut,
    status_code=status.HTTP_201_CREATED,
    description="Учебное пополнение собственного счёта, без внешнего денежного перевода.",
)
async def topup(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, data: TopupIn
):
    return await service.topup(session, client_id, data)


@router.get("/operations", response_model=list[OperationOut])
async def get_operations(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    account_id: UUID | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    return await service.list_operations(session, client_id, account_id, limit, offset)


@router.get("/operations/summary", response_model=SummaryOut)
async def get_summary(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    year: int | None = Query(None, ge=1, le=9998),
    month: int | None = Query(None, ge=1, le=12),
    currency: str = Query("RUB", min_length=1, max_length=20, description="Валюта счетов"),
):
    today = datetime.now(timezone.utc)
    return await service.summary(
        session, client_id, year or today.year, month or today.month, currency.upper()
    )


@router.get("/operations/{operation_id}", response_model=OperationOut)
async def get_operation(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, operation_id: UUID
):
    return await service.get_operation(session, client_id, operation_id)


@router.get("/operations/{operation_id}/status", response_model=OperationStatusOut)
async def get_operation_status(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, operation_id: UUID
):
    return await service.get_operation(session, client_id, operation_id)


@router.get("/favorites", response_model=list[FavoriteOut])
async def get_favorites(session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID):
    return await service.list_favorites(session, client_id)


@router.post("/favorites", response_model=FavoriteOut, status_code=status.HTTP_201_CREATED)
async def add_favorite(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, data: FavoriteIn
):
    return await service.add_favorite(session, client_id, data)


@router.delete("/favorites/{favorite_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_favorite(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, favorite_id: UUID
):
    await service.delete_favorite(session, client_id, favorite_id)


@router.get("/recipients/recently", response_model=list[RecentOut])
async def get_recent_recipients(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    limit: int = Query(20, ge=1, le=100),
):
    return await service.recent_recipients(session, client_id, limit)
