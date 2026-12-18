from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.http import call
from core.contracts import OperationOut
from support.models import SupportRequest

from support.schemas import RequestIn, RequestUpdate


async def get_payment_operation_for_client(
    session: AsyncSession, client_id: UUID, operation_id: UUID
):
    return OperationOut.model_validate(
        await call("payments", f"/operations/{operation_id}", owner=client_id)
    )


async def get_operation_for_client(
    session: AsyncSession,
    client_id: UUID,
    data: RequestIn,
):
    if data.operation_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Нет операции"
        )
    return await get_payment_operation_for_client(session, client_id, data.operation_id)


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
        await call("faq", f"/faq/{data.faq_id}", owner=client_id)
    request = SupportRequest(client_id=client_id, **data.model_dump())
    if data.operation_id:
        request.dispute_result = "На рассмотрении"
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
