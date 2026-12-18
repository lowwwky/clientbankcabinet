from datetime import datetime, timezone
from uuid import UUID
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from support.models import SupportRequest
from core.contracts import Identity
from core.http import call
from support.schemas import DisputeIn, RequestStatus


async def requests(
    session: AsyncSession,
    status: RequestStatus | None = None,
    employee_id: UUID | None = None,
):
    query = select(SupportRequest)
    if status:
        query = query.where(SupportRequest.status == status)
    if employee_id:
        query = query.where(SupportRequest.assigned_employee_id == employee_id)
    return (
        await session.scalars(query.order_by(SupportRequest.created_at.desc()))
    ).all()


async def get_request(
    session: AsyncSession, request_id: UUID, actor: Identity | None = None
) -> SupportRequest:
    item = await session.get(
        SupportRequest, request_id, with_for_update=actor is not None
    )
    if item is None:
        raise HTTPException(404, "Обращение не найдено")
    if (
        actor
        and item.assigned_employee_id not in (None, actor.id)
        and not actor.is_admin
    ):
        raise HTTPException(403, "Обращение назначено другому оператору")
    return item


async def assign(
    session: AsyncSession, request_id: UUID, actor: Identity
) -> SupportRequest:
    item = await get_request(session, request_id, actor)
    if item.status != "Создано" or item.assigned_employee_id:
        raise HTTPException(422, "Взять в работу можно только новое обращение")
    person = await call("clients", "/clients/me/info/", owner=actor.client_id)
    item.assigned_employee_id = actor.id
    item.assigned_employee_name = person["first_name"] + " " + person["last_name"]
    item.status = "В работе"
    await session.commit()
    return item


async def change_status(
    session: AsyncSession, request_id: UUID, actor: Identity, new_status: str
) -> SupportRequest:
    item = await get_request(session, request_id, actor)
    if item.status != "В работе" or new_status != "Закрыто":
        raise HTTPException(
            422,
            "Для начала работы используйте assign. Закрыть можно только обращение в работе",
        )
    if item.operation_id and item.dispute_result not in ("Удовлетворён", "Отклонён"):
        raise HTTPException(422, "Сначала укажите решение по спору")
    item.status = new_status
    item.closed_at = datetime.now(timezone.utc)
    await session.commit()
    return item


async def decide(
    session: AsyncSession, request_id: UUID, actor: Identity, data: DisputeIn
) -> SupportRequest:
    item = await get_request(session, request_id, actor)
    if not item.operation_id or item.status != "В работе" or item.decided_at:
        raise HTTPException(
            422, "Решение доступно только для нерешённого спора в работе"
        )
    item.dispute_result = data.dispute_result
    item.decision_text = data.decision_text
    item.decided_at = datetime.now(timezone.utc)
    await session.commit()
    return item
