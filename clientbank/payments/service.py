import logging
from collections.abc import Callable
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.models.payments import Favorite, Operation, RecentRecipient, Transfer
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
from products import service as products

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
        await products.get_own_account(session, account_id, client_id)
        account_ids = [account_id]
    else:
        accounts = await products.list_accounts(session, client_id)
        account_ids = [account.account_id for account in accounts]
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
        await products.get_own_account(session, operation.source_account_id, client_id)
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
    accounts = await products.list_accounts(session, client_id)
    account_ids = [
        account.account_id for account in accounts if account.currency == currency
    ]
    zero = Decimal("0.00")
    if not account_ids:
        return SummaryOut(year=year, month=month, income=zero, expenses=zero)

    # Движения между своими счетами не являются доходами и расходами клиента.
    query = select(
        func.sum(case((Operation.operation_type == "Пополнение", Operation.amount), else_=0)),
        func.sum(
            case(
                (Operation.operation_type.in_(["Перевод", "Платёж", "Списание"]), Operation.amount),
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
    query = select(Favorite).where(Favorite.client_id == client_id).order_by(
        Favorite.name, Favorite.favorite_id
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
        .order_by(RecentRecipient.last_used_at.desc(), RecentRecipient.recipient_id.desc())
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
    account_id: UUID, kind: str, amount: Decimal, description: str | None,
    *, operation_id: UUID | None = None, status: str = SUCCESS,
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


async def transfer(
    session: AsyncSession, client_id: UUID, data: TransferIn
) -> TransferOut:
    operation_id = uuid4()
    transfer_id = uuid4()
    own = data.transfer_type == OWN_TRANSFER
    bank = "Внутренний перевод" if own else data.recipient_bank
    try:
        if own:
            destination_id = UUID(data.recipient)
            await products.transfer_between_own_accounts(
                session, data.source_account_id, destination_id, client_id,
                data.amount, card_id=data.card_id,
            )
            operation = _operation(
                data.source_account_id, OWN_DEBIT, data.amount, data.message,
                operation_id=operation_id,
            )
            session.add(
                _operation(destination_id, OWN_CREDIT, data.amount, data.message)
            )
        else:
            # Все проверки счёта/карты и блокировка строк делаются сервисом products.
            await products.debit_account(
                session, data.source_account_id, client_id, data.amount,
                card_id=data.card_id,
            )
            payment_status = _gateway_status(
                lambda: gateway.send_transfer(
                    operation_id, data.transfer_type, data.recipient, bank, data.amount
                )
            )
            if payment_status != SUCCESS:
                # Отменяем списание, затем сохраняем только запись неуспешной операции.
                await session.rollback()
            operation = _operation(
                data.source_account_id, "Перевод", data.amount,
                data.message if payment_status == SUCCESS else _failure_description(payment_status),
                operation_id=operation_id, status=payment_status,
            )
        session.add(operation)
        await session.flush()
        session.add(
            Transfer(
                transfer_id=transfer_id,
                operation_id=operation_id,
                recipient=data.recipient,
                recipient_bank=bank,
                transfer_type=data.transfer_type,
                message=data.message,
            )
        )
        if data.transfer_type == PHONE_TRANSFER and operation.status == SUCCESS:
            await remember_recipient(
                session, client_id, data.recipient, data.recipient_name
            )

        await session.commit()
    except Exception:
        await session.rollback()
        raise

    return TransferOut(
        operation_id=operation_id,
        transfer_id=transfer_id,
        status=operation.status,
        amount=operation.amount,
        source_account_id=operation.source_account_id,
        recipient=data.recipient,
        recipient_bank=bank,
        transfer_type=data.transfer_type,
        date=operation.date,
        message=data.message,
        description=operation.description,
    )


async def pay(
    session: AsyncSession, client_id: UUID, data: PaymentIn
) -> Operation:
    operation_id = uuid4()
    try:
        await products.debit_account(
            session, data.source_account_id, client_id, data.amount,
            card_id=data.card_id,
        )
        payment_status = _gateway_status(
            lambda: gateway.send_payment(
                operation_id, data.recipient, data.recipient_bank, data.amount
            )
        )
        description = f"Платёж: {data.recipient} ({data.recipient_bank})"
        if data.message:
            description += f". {data.message}"
        if payment_status != SUCCESS:
            await session.rollback()
            description = _failure_description(payment_status)
        operation = _operation(
            data.source_account_id, "Платёж", data.amount, description,
            operation_id=operation_id, status=payment_status,
        )
        session.add(operation)
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    return operation


async def topup(
    session: AsyncSession, client_id: UUID, data: TopupIn
) -> Operation:
    operation_id = uuid4()
    try:
        await products.credit_account(session, data.account_id, client_id, data.amount)
        payment_status = _gateway_status(
            lambda: gateway.send_topup(operation_id, data.amount)
        )
        if payment_status != SUCCESS:
            await session.rollback()
        operation = _operation(
            data.account_id, "Пополнение", data.amount,
            data.description if payment_status == SUCCESS else _failure_description(payment_status),
            operation_id=operation_id, status=payment_status,
        )
        session.add(operation)
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    return operation
