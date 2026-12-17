from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.models.payments import Operation
from core.models.products import Account
from core.models.support import SupportRequest
from faq.service import get_faq
from support.schemas import RequestIn, RequestUpdate


async def get_operation_for_client(
    session: AsyncSession,
    client_id: UUID,
    data: RequestIn,
):
    if data.operation_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Нет операции"
        )
    operation = await session.get(Operation, data.operation_id)
    account = (
        await session.get(Account, operation.source_account_id) if operation else None
    )
    if account is None or account.client_id != client_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Операция не найдена"
        )
    return operation


async def list_requests(
    session: AsyncSession,
    client_id: UUID,
) -> list[SupportRequest]:
    result = await session.scalars(
        select(SupportRequest)
        .where(SupportRequest.client_id == client_id)
        .order_by(SupportRequest.created_at.desc())
    )
    return list(result.all())


async def get_own_request(
    session: AsyncSession,
    client_id: UUID,
    request_id: UUID,
    *,
    lock: bool = False,
) -> SupportRequest:
    request = await session.get(SupportRequest, request_id, with_for_update=lock)
    if request is None or request.client_id != client_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Заявка не найдена"
        )
    return request


async def open_request(
    session: AsyncSession,
    client_id: UUID,
    data: RequestIn,
):
    if data.operation_id:
        await get_operation_for_client(session, client_id, data)
    if data.faq_id:
        await get_faq(session, data.faq_id, lock=True)
    request = SupportRequest(client_id=client_id, **data.model_dump())
    session.add(request)
    await session.commit()
    await session.refresh(request)
    return request


async def update_request(
    session: AsyncSession, client_id: UUID, request_id: UUID, update_data: RequestUpdate
):
    request = await get_own_request(
        session=session, request_id=request_id, client_id=client_id, lock=True
    )
    if request.status != "Создано":
        raise HTTPException(422, "Можно изменить только новое обращение")
    for field, value in update_data.model_dump(exclude_unset=True).items():
        setattr(request, field, value)
    await session.commit()
    await session.refresh(request)
    return request


async def change_status(
    session: AsyncSession, request_id: UUID, employee_id: UUID, new_status: str
) -> SupportRequest:
    item = await session.get(SupportRequest, request_id, with_for_update=True)
    if item is None:
        raise HTTPException(404, "Обращение не найдено")
    transitions = {"Создано": "В работе", "В работе": "Закрыто"}
    if transitions.get(item.status) != new_status:
        raise HTTPException(422, "Недопустимый переход статуса")
    item.status = new_status
    item.assigned_employee_id = employee_id
    if new_status == "Закрыто":
        item.closed_at = datetime.now(timezone.utc)
    await session.commit()
    return item
