import logging
from collections.abc import Callable
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payments.models import Favorite, Operation, RecentRecipient, Transfer
from payments import gateway
from payments.schemas import (
    FavoriteIn,
    OperationOut,
    PaymentIn,
    SummaryOut,
    TopupIn,
    TransferIn,
    TransferOut,
)
from core.http import call
from core.contracts import Movement

logger = logging.getLogger("bank.payments")

OWN_TRANSFER = "между своими счетами"
PHONE_TRANSFER = "по номеру телефона"
OWN_DEBIT = "Перевод между своими счетами"
OWN_CREDIT = "Зачисление между своими счетами"
SUCCESS = "Успешно"


async def list_operations(
    session: AsyncSession,
    client_id: UUID,
    account_id: UUID | None = None,
    limit: int | None = 50,
    offset: int = 0,
) -> list[Operation]:
    if account_id is not None:
        await call("products", f"/products/accounts/{account_id}", owner=client_id)
        account_ids = [account_id]
    else:
        accounts = await call("products", "/products/accounts", owner=client_id)
        account_ids = [UUID(account["account_id"]) for account in accounts]
    if not account_ids:
        return []
    query = (
        select(Operation)
        .where(Operation.source_account_id.in_(account_ids))
        .order_by(Operation.date.desc(), Operation.operation_id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(await session.scalars(query))


async def get_operation(
    session: AsyncSession, client_id: UUID, operation_id: UUID
) -> Operation:
    operation = await session.get(Operation, operation_id)
    if operation is None:
        raise HTTPException(404, "Операция не найдена")
    try:
        await call(
            "products",
            f"/products/accounts/{operation.source_account_id}",
            owner=client_id,
        )
    except HTTPException as error:
        if error.status_code != 404:
            raise
        raise HTTPException(404, "Операция не найдена") from error
    return operation


async def get_operation_for_client(
    session: AsyncSession, client_id: UUID, operation_id: UUID
) -> OperationOut:
    """Общий DTO операции для других сервисов, с проверкой владельца."""
    return OperationOut.model_validate(
        await get_operation(session, client_id, operation_id)
    )


async def summary(
    session: AsyncSession, client_id: UUID, year: int, month: int, currency: str = "RUB"
) -> SummaryOut:
    start = datetime(year, month, 1, tzinfo=timezone.utc)
    end = (
        datetime(year + 1, 1, 1, tzinfo=timezone.utc)
        if month == 12
        else datetime(year, month + 1, 1, tzinfo=timezone.utc)
    )
    accounts = await call("products", "/products/accounts", owner=client_id)
    account_ids = [
        UUID(account["account_id"])
        for account in accounts
        if account["currency"] == currency
    ]
    zero = Decimal("0.00")
    if not account_ids:
        return SummaryOut(year=year, month=month, income=zero, expenses=zero)

    # Движения между своими счетами не являются доходами и расходами клиента.
    query = select(
        func.sum(
            case((Operation.operation_type == "Пополнение", Operation.amount), else_=0)
        ),
        func.sum(
            case(
                (
                    Operation.operation_type.in_(["Перевод", "Платёж", "Списание"]),
                    Operation.amount,
                ),
                else_=0,
            )
        ),
    ).where(
        Operation.source_account_id.in_(account_ids),
        Operation.date >= start,
        Operation.date < end,
        Operation.status == SUCCESS,
    )
    income, expenses = (await session.execute(query)).one()
    return SummaryOut(
        year=year, month=month, income=income or zero, expenses=expenses or zero
    )


async def list_favorites(session: AsyncSession, client_id: UUID) -> list[Favorite]:
    query = (
        select(Favorite)
        .where(Favorite.client_id == client_id)
        .order_by(Favorite.name, Favorite.favorite_id)
    )
    return list(await session.scalars(query))


async def add_favorite(
    session: AsyncSession, client_id: UUID, data: FavoriteIn
) -> Favorite:
    favorite = Favorite(client_id=client_id, **data.model_dump())
    session.add(favorite)
    await session.commit()
    return favorite


async def delete_favorite(
    session: AsyncSession, client_id: UUID, favorite_id: UUID
) -> None:
    favorite = await session.get(Favorite, favorite_id)
    if favorite is None or favorite.client_id != client_id:
        raise HTTPException(404, "Избранный платёж не найден")
    await session.delete(favorite)
    await session.commit()


async def recent_recipients(
    session: AsyncSession, client_id: UUID, limit: int = 20
) -> list[RecentRecipient]:
    query = (
        select(RecentRecipient)
        .where(RecentRecipient.client_id == client_id)
        .order_by(
            RecentRecipient.last_used_at.desc(), RecentRecipient.recipient_id.desc()
        )
    )
    result = []
    seen = set()
    for recipient in await session.scalars(query):
        if recipient.phone not in seen:
            seen.add(recipient.phone)
            result.append(recipient)
            if len(result) == limit:
                break
    return result


async def remember_recipient(
    session: AsyncSession, client_id: UUID, phone: str, name: str | None
) -> None:
    query = (
        select(RecentRecipient)
        .where(
            RecentRecipient.client_id == client_id,
            RecentRecipient.phone == phone,
        )
        .order_by(RecentRecipient.last_used_at.desc())
        .limit(1)
        .with_for_update()
    )
    recent = await session.scalar(query)
    if recent is None:
        recent = RecentRecipient(client_id=client_id, phone=phone, name=name or phone)
        session.add(recent)
    elif name:
        recent.name = name
    recent.last_used_at = datetime.now(timezone.utc)


def _gateway_status(call: Callable[[], str]) -> str:
    try:
        result = call()
    except Exception:
        # Никаких реквизитов клиента в логах.
        logger.warning("Учебный платёжный шлюз недоступен")
        return "Ошибка"
    if result in (SUCCESS, "Отклонено", "Ошибка"):
        return result
    logger.warning("Неизвестный статус учебного платёжного шлюза")
    return "Ошибка"


def _failure_description(status: str) -> str:
    if status == "Отклонено":
        return "Операция отклонена учебным платёжным шлюзом"
    return "Ошибка учебного платёжного шлюза"


def _operation(
    account_id: UUID,
    kind: str,
    amount: Decimal,
    description: str | None,
    *,
    operation_id: UUID | None = None,
    status: str = SUCCESS,
) -> Operation:
    return Operation(
        operation_id=operation_id or uuid4(),
        source_account_id=account_id,
        operation_type=kind,
        amount=amount,
        date=datetime.now(timezone.utc),
        status=status,
        description=description,
    )


async def execute(
    session: AsyncSession,
    client_id: UUID,
    op: Operation,
    movement: Movement,
    gateway_call: Callable[[], str] | None = None,
    transfer: Transfer | None = None,
    recipient_name: str | None = None,
) -> Operation:
    await call("products", f"/products/accounts/{movement.account_id}", owner=client_id)
    key = op.operation_id
    path = f"/products/internal/movements/{key}"
    payload = movement.model_dump(mode="json")
    op.status = "В обработке"
    session.add(op)
    await session.commit()

    async def cancel():
        try:
            await call(
                "products",
                path + "/cancel",
                method="POST",
                owner=client_id,
                data=payload,
            )
        except HTTPException as error:
            raise HTTPException(503, f"Нужна сверка операции {key}") from error

    try:
        await call("products", path, method="POST", owner=client_id, data=payload)
    except HTTPException as error:
        if error.status_code >= 500:
            await cancel()
            op.status = "Ошибка"
        else:
            # Продукты отказали до списания. Не добавляем в выписку.
            await session.delete(op)
        await session.commit()
        raise

    result = _gateway_status(gateway_call) if gateway_call else SUCCESS
    if result != SUCCESS:
        await cancel()
    try:
        op.status = result
        if result != SUCCESS:
            op.description = _failure_description(result)
        if transfer:
            session.add(transfer)
            if result == SUCCESS and transfer.transfer_type == PHONE_TRANSFER:
                await remember_recipient(
                    session, client_id, transfer.recipient, recipient_name
                )
        if movement.kind == "transfer":
            session.add(
                _operation(
                    movement.destination_id, OWN_CREDIT, movement.amount, op.description
                )
            )
        await session.commit()
    except Exception:
        await session.rollback()
        # При потере подтверждения COMMIT сначала проверяем фактический статус.
        saved = await session.get(Operation, key, populate_existing=True)
        if saved and saved.status == "В обработке":
            await cancel()
            saved.status = "Ошибка"
            await session.commit()
        raise
    return op


async def transfer(
    session: AsyncSession, client_id: UUID, data: TransferIn
) -> TransferOut:
    own = data.transfer_type == OWN_TRANSFER
    bank = "Внутренний перевод" if own else data.recipient_bank
    op = _operation(
        data.source_account_id,
        OWN_DEBIT if own else "Перевод",
        data.amount,
        data.message,
    )
    details = Transfer(
        transfer_id=uuid4(),
        operation_id=op.operation_id,
        recipient=data.recipient,
        recipient_bank=bank,
        transfer_type=data.transfer_type,
        message=data.message,
    )
    movement = Movement(
        account_id=data.source_account_id,
        amount=data.amount,
        card_id=data.card_id,
        kind="transfer" if own else "debit",
        destination_id=UUID(data.recipient) if own else None,
    )
    await execute(
        session,
        client_id,
        op,
        movement,
        (
            None
            if own
            else lambda: gateway.send_transfer(
                op.operation_id, data.transfer_type, data.recipient, bank, data.amount
            )
        ),
        details,
        data.recipient_name,
    )
    return TransferOut(
        operation_id=op.operation_id,
        transfer_id=details.transfer_id,
        status=op.status,
        amount=op.amount,
        source_account_id=op.source_account_id,
        recipient=data.recipient,
        recipient_bank=bank,
        transfer_type=data.transfer_type,
        date=op.date,
        message=data.message,
        description=op.description,
    )


async def pay(session: AsyncSession, client_id: UUID, data: PaymentIn) -> Operation:
    description = f"Платёж: {data.recipient} ({data.recipient_bank})"
    if data.message:
        description += f". {data.message}"
    op = _operation(data.source_account_id, "Платёж", data.amount, description)
    movement = Movement(
        account_id=data.source_account_id,
        amount=data.amount,
        kind="debit",
        card_id=data.card_id,
    )
    return await execute(
        session,
        client_id,
        op,
        movement,
        lambda: gateway.send_payment(
            op.operation_id, data.recipient, data.recipient_bank, data.amount
        ),
    )


async def topup(session: AsyncSession, client_id: UUID, data: TopupIn) -> Operation:
    op = _operation(data.account_id, "Пополнение", data.amount, data.description)
    movement = Movement(account_id=data.account_id, amount=data.amount, kind="credit")
    return await execute(
        session,
        client_id,
        op,
        movement,
        lambda: gateway.send_topup(op.operation_id, data.amount),
    )
