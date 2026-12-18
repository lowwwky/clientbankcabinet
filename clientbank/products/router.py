from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from core.dependencies import CURRENT_CLIENT_ID, SESSION_DEPENDENCY
from core.contracts import OperationOut
from products import service
from products.schemas import (
    AccountBalanceOut,
    AccountCreate,
    AccountDetailOut,
    AccountOut,
    AccountRequisitesOut,
    AccountTariffOut,
    CardCreate,
    CardLimitIn,
    CardOut,
    CardPinIn,
    CardRequisitesOut,
    CardSettingsIn,
)

router = APIRouter(prefix="/products", tags=["Банковские продукты"])


@router.get("/accounts", response_model=list[AccountOut])
async def get_accounts(session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID):
    return await service.list_accounts(session, client_id)


@router.post(
    "/accounts", response_model=AccountOut, status_code=status.HTTP_201_CREATED
)
async def create_account(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, data: AccountCreate
):
    return await service.create_account(session, client_id, data)


@router.get("/accounts/{account_id}", response_model=AccountDetailOut)
async def get_account(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, account_id: UUID
):
    account = await service.get_own_account(session, account_id, client_id)
    return await service.account_detail(session, account)


@router.get("/accounts/{account_id}/balance", response_model=AccountBalanceOut)
async def get_balance(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, account_id: UUID
):
    return await service.get_own_account(session, account_id, client_id)


@router.get("/accounts/{account_id}/requisites", response_model=AccountRequisitesOut)
async def get_account_requisites(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, account_id: UUID
):
    return await service.get_own_account(session, account_id, client_id)


@router.get("/accounts/{account_id}/tariff", response_model=AccountTariffOut)
async def get_tariff(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, account_id: UUID
):
    return await service.get_own_account(session, account_id, client_id)


@router.get("/accounts/{account_id}/cards", response_model=list[CardOut])
async def get_account_cards(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, account_id: UUID
):
    cards = await service.list_cards(session, account_id, client_id)
    return [service.card_out(card) for card in cards]


@router.post(
    "/accounts/{account_id}/cards",
    response_model=CardOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_card(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    account_id: UUID,
    data: CardCreate,
):
    card = await service.create_card(session, account_id, client_id, data)
    return service.card_out(card)


@router.get("/accounts/{account_id}/statement", response_model=list[OperationOut])
async def get_statement(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    account_id: UUID,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return await service.account_statement(
        session, client_id, account_id, limit, offset
    )


@router.get("/cards/{card_id}", response_model=CardOut)
async def get_card(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, card_id: UUID
):
    card, _ = await service.get_own_card(session, card_id, client_id)
    return service.card_out(card)


@router.get("/cards/{card_id}/requisites", response_model=CardRequisitesOut)
async def get_card_requisites(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    card_id: UUID,
    response: Response,
):
    card, account = await service.get_own_card(session, card_id, client_id)
    response.headers["Cache-Control"] = "no-store"
    return service.card_requisites(card, account)


@router.post("/cards/{card_id}/block", response_model=CardOut)
async def block_card(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, card_id: UUID
):
    card, _ = await service.get_own_card(session, card_id, client_id, lock=True)
    await service.change_status(
        session, card, "Заблокирована", ("Активна", "Заморожена")
    )
    return service.card_out(card)


@router.post("/cards/{card_id}/freeze", response_model=CardOut)
async def freeze_card(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, card_id: UUID
):
    card, _ = await service.get_own_card(session, card_id, client_id, lock=True)
    await service.change_status(session, card, "Заморожена", ("Активна",))
    return service.card_out(card)


@router.post("/cards/{card_id}/unfreeze", response_model=CardOut)
async def unfreeze_card(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, card_id: UUID
):
    card, _ = await service.get_own_card(session, card_id, client_id, lock=True)
    await service.change_status(session, card, "Активна", ("Заморожена",))
    return service.card_out(card)


@router.post(
    "/cards/{card_id}/reissue",
    response_model=CardOut,
    status_code=status.HTTP_201_CREATED,
)
async def reissue_card(
    session: SESSION_DEPENDENCY, client_id: CURRENT_CLIENT_ID, card_id: UUID
):
    card, account = await service.get_own_card(session, card_id, client_id, lock=True)
    replacement = await service.reissue_card(session, card, account)
    return service.card_out(replacement)


@router.patch("/cards/{card_id}/settings", response_model=CardOut)
async def update_card_settings(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    card_id: UUID,
    data: CardSettingsIn,
):
    card, _ = await service.get_own_card(session, card_id, client_id, lock=True)
    await service.update_settings(session, card, data)
    return service.card_out(card)


@router.patch("/cards/{card_id}/limit", response_model=CardOut)
async def update_card_limit(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    card_id: UUID,
    data: CardLimitIn,
):
    card, _ = await service.get_own_card(session, card_id, client_id, lock=True)
    await service.update_settings(session, card, CardSettingsIn(limit=data.limit))
    return service.card_out(card)


@router.patch("/cards/{card_id}/pin", status_code=status.HTTP_204_NO_CONTENT)
async def update_card_pin(
    session: SESSION_DEPENDENCY,
    client_id: CURRENT_CLIENT_ID,
    card_id: UUID,
    data: CardPinIn,
) -> None:
    card, account = await service.get_own_card(session, card_id, client_id, lock=True)
    await service.change_pin(session, card, account, data)


from core.http import InternalId
from core.contracts import Movement


@router.post(
    "/internal/movements/{operation_id}", include_in_schema=False, status_code=204
)
async def apply(
    session: SESSION_DEPENDENCY,
    client_id: InternalId,
    operation_id: UUID,
    data: Movement,
) -> None:
    await service.move(session, client_id, operation_id, data, cancel=False)


@router.post(
    "/internal/movements/{operation_id}/cancel",
    include_in_schema=False,
    status_code=204,
)
async def compensate(
    session: SESSION_DEPENDENCY,
    client_id: InternalId,
    operation_id: UUID,
    data: Movement,
) -> None:
    await service.move(session, client_id, operation_id, data, cancel=True)
