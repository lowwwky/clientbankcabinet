from datetime import date
from decimal import Decimal
import secrets
from uuid import UUID, uuid4

from fastapi import HTTPException
from fastapi_users.password import PasswordHelper
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from products.models import Account, Card
from products.schemas import (
    AccountCreate,
    AccountDetailOut,
    CardCreate,
    CardOut,
    CardPinIn,
    CardRequisitesOut,
    CardSettingsIn,
)

MAX_AMOUNT = Decimal("9999999999999999.99")
password_helper = PasswordHelper()


def mask_card(number: str) -> str:
    digits = number.replace(" ", "")
    return "**** **** **** " + digits[-4:]


def card_out(card: Card) -> CardOut:
    return CardOut(
        card_id=card.card_id,
        account_id=card.account_id,
        masked_number=mask_card(card.card_number),
        card_type=card.card_type,
        expiration_date=card.expiration_date,
        status=card.status,
        internet_payments_enabled=card.internet_payments_enabled,
        cash_withdrawal_enabled=card.cash_withdrawal_enabled,
        limit=card.limit,
    )


async def create_account(
    session: AsyncSession, client_id: UUID, data: AccountCreate
) -> Account:
    account = Account(
        client_id=client_id,
        account_number=f"DEMO-{uuid4().hex}",
        name=data.name,
        balance=Decimal("0.00"),
        currency=data.currency,
        tariff=data.tariff,
        status="Активен",
    )
    session.add(account)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(409, "Не удалось создать счёт") from exc
    await session.refresh(account)
    return account


async def list_accounts(session: AsyncSession, client_id: UUID) -> list[Account]:
    accounts = await session.scalars(
        select(Account)
        .where(Account.client_id == client_id)
        .order_by(Account.account_id)
    )
    return list(accounts.all())


async def get_own_account(
    session: AsyncSession,
    account_id: UUID,
    client_id: UUID,
    *,
    lock: bool = False,
) -> Account:
    query = select(Account).where(
        Account.account_id == account_id, Account.client_id == client_id
    )
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    account = await session.scalar(query)
    if account is None:
        raise HTTPException(404, "Счёт не найден")
    return account


async def lock_owned_accounts(
    session: AsyncSession, client_id: UUID, account_ids: list[UUID]
) -> dict[UUID, Account]:
    # Берём блокировки в одном порядке для встречных переводов.
    accounts = {}
    for account_id in sorted(set(account_ids)):
        accounts[account_id] = await get_own_account(
            session, account_id, client_id, lock=True
        )
    return accounts


async def list_cards(
    session: AsyncSession, account_id: UUID, client_id: UUID
) -> list[Card]:
    account = await get_own_account(session, account_id, client_id)
    cards = await session.scalars(
        select(Card).where(Card.account_id == account.account_id).order_by(Card.card_id)
    )
    return list(cards.all())


async def account_detail(session: AsyncSession, account: Account) -> AccountDetailOut:
    cards = await list_cards(session, account.account_id, account.client_id)
    out = AccountDetailOut.model_validate(account)
    out.cards = [card_out(card) for card in cards]
    return out


async def account_statement(
    session: AsyncSession,
    client_id: UUID,
    account_id: UUID,
    limit: int,
    offset: int,
):
    from core.http import call

    await get_own_account(session, account_id, client_id)
    return await call(
        "payments",
        "/operations",
        owner=client_id,
        params={"account_id": str(account_id), "limit": limit, "offset": offset},
    )


async def get_own_card(
    session: AsyncSession,
    card_id: UUID,
    client_id: UUID,
    *,
    lock: bool = False,
) -> tuple[Card, Account]:
    account_id = await session.scalar(
        select(Card.account_id)
        .join(Account, Card.account_id == Account.account_id)
        .where(Card.card_id == card_id, Account.client_id == client_id)
    )
    if account_id is None:
        raise HTTPException(404, "Карта не найдена")
    account = await get_own_account(session, account_id, client_id, lock=lock)
    query = select(Card).where(
        Card.card_id == card_id, Card.account_id == account.account_id
    )
    # Один порядок блокировок для всех операций: сначала счёт, затем карта.
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    card = await session.scalar(query)
    if card is None:
        raise HTTPException(404, "Карта не найдена")
    return card, account


def card_requisites(card: Card, account: Account) -> CardRequisitesOut:
    return CardRequisitesOut(
        card_number=card.card_number,
        expiration_date=card.expiration_date,
        account_number=account.account_number,
    )


def check_active_account(account: Account) -> None:
    if account.status != "Активен":
        raise HTTPException(409, "Счёт не активен")


def check_active_card(card: Card) -> None:
    if card.status != "Активна":
        raise HTTPException(409, "Карта не активна")
    if card.expiration_date < date.today():
        raise HTTPException(409, "Срок действия карты истёк")


def check_amount(amount: Decimal) -> None:
    if (
        not amount.is_finite()
        or amount <= 0
        or amount > MAX_AMOUNT
        or amount.quantize(Decimal("0.01")) != amount
    ):
        raise HTTPException(422, "Некорректная сумма")


async def check_card_payment(
    session: AsyncSession,
    card_id: UUID,
    account: Account,
    client_id: UUID,
    amount: Decimal,
) -> None:
    card, _ = await get_own_card(session, card_id, client_id)
    if card.account_id != account.account_id:
        raise HTTPException(422, "Карта не относится к счёту списания")
    card, _ = await get_own_card(session, card_id, client_id, lock=True)
    check_active_card(card)
    if not card.internet_payments_enabled:
        raise HTTPException(409, "Интернет-платежи по карте отключены")
    # Нулевой лимит в существующей модели — лимит не установлен.
    if card.limit > 0 and amount > card.limit:
        raise HTTPException(409, "Превышен лимит карты")


async def debit_account(
    session: AsyncSession,
    account_id: UUID,
    client_id: UUID,
    amount: Decimal,
    *,
    card_id: UUID | None = None,
) -> Account:
    check_amount(amount)
    account = await get_own_account(session, account_id, client_id, lock=True)
    check_active_account(account)
    if card_id is not None:
        await check_card_payment(session, card_id, account, client_id, amount)
    if account.balance < amount:
        raise HTTPException(409, "Недостаточно средств")
    account.balance -= amount
    await session.flush()
    return account


async def credit_account(
    session: AsyncSession,
    account_id: UUID,
    client_id: UUID,
    amount: Decimal,
) -> Account:
    check_amount(amount)
    account = await get_own_account(session, account_id, client_id, lock=True)
    check_active_account(account)
    if account.balance + amount > MAX_AMOUNT:
        raise HTTPException(409, "Превышен максимальный баланс")
    account.balance += amount
    await session.flush()
    return account


async def transfer_between_own_accounts(
    session: AsyncSession,
    source_account_id: UUID,
    destination_account_id: UUID,
    client_id: UUID,
    amount: Decimal,
    *,
    card_id: UUID | None = None,
) -> tuple[Account, Account]:
    check_amount(amount)
    if source_account_id == destination_account_id:
        raise HTTPException(422, "Счета списания и зачисления должны различаться")
    accounts = await lock_owned_accounts(
        session, client_id, [source_account_id, destination_account_id]
    )
    source = accounts[source_account_id]
    destination = accounts[destination_account_id]
    check_active_account(source)
    check_active_account(destination)
    if source.currency != destination.currency:
        raise HTTPException(422, "Перевод между счетами в разных валютах недоступен")
    if card_id is not None:
        await check_card_payment(session, card_id, source, client_id, amount)
    if source.balance < amount:
        raise HTTPException(409, "Недостаточно средств")
    if destination.balance + amount > MAX_AMOUNT:
        raise HTTPException(409, "Превышен максимальный баланс")
    source.balance -= amount
    destination.balance += amount
    await session.flush()
    return source, destination


async def change_status(
    session: AsyncSession,
    card: Card,
    new_status: str,
    allowed_from: tuple[str, ...],
) -> Card:
    if card.status not in allowed_from:
        raise HTTPException(
            409, f"Нельзя выполнить действие: карта в статусе «{card.status}»"
        )
    card.status = new_status
    await session.commit()
    return card


async def update_settings(
    session: AsyncSession, card: Card, data: CardSettingsIn
) -> Card:
    if card.status in ("Заблокирована", "Закрыта"):
        raise HTTPException(
            409, "Настройки недоступны для заблокированной или закрытой карты"
        )
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise HTTPException(400, "Не указано, что менять")
    for field, value in changes.items():
        setattr(card, field, value)
    await session.commit()
    return card


async def new_card_number(session: AsyncSession) -> str:
    # Учебный номер, не относящийся к платёжной сети.
    for _ in range(10):
        number = f"000000{secrets.randbelow(10**10):010d}"
        if (
            await session.scalar(select(Card.card_id).where(Card.card_number == number))
            is None
        ):
            return number
    raise HTTPException(503, "Не удалось подобрать номер карты")


async def create_card(
    session: AsyncSession, account_id: UUID, client_id: UUID, data: CardCreate
) -> Card:
    account = await get_own_account(session, account_id, client_id, lock=True)
    check_active_account(account)
    today = date.today()
    card = Card(
        account_id=account.account_id,
        card_number=await new_card_number(session),
        card_type=data.card_type,
        expiration_date=date(today.year + 3, today.month, 1),
        status="Активна",
    )
    session.add(card)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            409, "Не удалось выпустить карту, повторите запрос"
        ) from exc
    await session.refresh(card)
    return card


async def reissue_card(session: AsyncSession, card: Card, account: Account) -> Card:
    check_active_account(account)
    if card.status == "Закрыта":
        raise HTTPException(409, "Закрытую карту нельзя перевыпустить")

    today = date.today()
    replacement = Card(
        account_id=account.account_id,
        card_number=await new_card_number(session),
        card_type=card.card_type,
        expiration_date=date(today.year + 3, today.month, 1),
        status="Активна",
        internet_payments_enabled=card.internet_payments_enabled,
        cash_withdrawal_enabled=card.cash_withdrawal_enabled,
        limit=card.limit,
    )
    card.status = "Закрыта"
    card.pin_hash = None
    session.add(replacement)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            409, "Не удалось перевыпустить карту, повторите запрос"
        ) from exc
    await session.refresh(replacement)
    return replacement


async def change_pin(
    session: AsyncSession, card: Card, account: Account, data: CardPinIn
) -> None:
    check_active_account(account)
    check_active_card(card)
    old_pin = data.old_pin.get_secret_value() if data.old_pin else None
    if card.pin_hash:
        if old_pin is None:
            raise HTTPException(400, "Укажите текущий ПИН-код")
        valid, _ = await run_in_threadpool(
            password_helper.verify_and_update, old_pin, card.pin_hash
        )
        if not valid:
            raise HTTPException(403, "Неверный текущий ПИН-код")
    card.pin_hash = await run_in_threadpool(
        password_helper.hash, data.pin.get_secret_value()
    )
    await session.commit()


from sqlalchemy import text
from products.models import MovementReceipt
from core.contracts import Movement


async def reverse(session: AsyncSession, client_id: UUID, data: Movement) -> None:
    ids = [data.account_id]
    if data.destination_id:
        ids.append(data.destination_id)
    accounts = await lock_owned_accounts(session, client_id, ids)
    source = accounts[data.account_id]
    if data.kind == "credit":
        source.balance -= data.amount
    else:
        source.balance += data.amount
        if data.kind == "transfer":
            accounts[data.destination_id].balance -= data.amount
    if any(not 0 <= a.balance <= MAX_AMOUNT for a in accounts.values()):
        raise HTTPException(409, "Нужна сверка остатков для компенсации")


async def move(
    session: AsyncSession,
    client_id: UUID,
    operation_id: UUID,
    data: Movement,
    *,
    cancel: bool,
) -> None:
    if (data.kind == "transfer") != (data.destination_id is not None):
        raise HTTPException(422, "Проверьте счёт назначения")
    # Блокируем даже ещё не созданную квитанцию. Отмена может прийти первой.
    if session.get_bind().dialect.name == "postgresql":
        await session.execute(
            text("SELECT pg_advisory_xact_lock(:k)"),
            {"k": int.from_bytes(operation_id.bytes[:8], signed=True)},
        )
    receipt = await session.get(MovementReceipt, operation_id)
    payload = data.model_dump(mode="json")
    if receipt:
        if receipt.client_id != client_id or receipt.payload != payload:
            raise HTTPException(409, "ID уже использован для другой операции")
        if receipt.cancelled and not cancel:
            raise HTTPException(409, "Операция отменена")
        if cancel and not receipt.cancelled:
            await reverse(session, client_id, data)
            receipt.cancelled = True
            await session.commit()
        return
    if not cancel:
        if data.kind == "transfer":
            await transfer_between_own_accounts(
                session,
                data.account_id,
                data.destination_id,
                client_id,
                data.amount,
                card_id=data.card_id,
            )
        elif data.kind == "debit":
            await debit_account(
                session, data.account_id, client_id, data.amount, card_id=data.card_id
            )
        else:
            await credit_account(session, data.account_id, client_id, data.amount)
    session.add(
        MovementReceipt(
            operation_id=operation_id,
            client_id=client_id,
            payload=payload,
            cancelled=cancel,
        )
    )
    await session.commit()
