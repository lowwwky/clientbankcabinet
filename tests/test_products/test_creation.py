from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select

from products.models import Card


async def test_create_account_and_card_requires_token(guest, products):
    account, *_ = products
    assert (await guest.post("/products/accounts", json={})).status_code == 401
    path = f"/products/accounts/{account.account_id}/cards"
    assert (await guest.post(path, json={})).status_code == 401


async def test_create_account_and_card_then_payment(client, test_client_obj):
    created = await client.post(
        "/products/accounts",
        json={"name": "Основной", "currency": "RUB", "tariff": "standard"},
    )
    assert created.status_code == 201, created.text
    account = created.json()
    assert account["client_id"] == str(test_client_obj.client_id)
    assert account["balance"] == "0.00"
    assert account["status"] == "Активен"
    account_id = account["account_id"]
    second = await client.post("/products/accounts", json={"name": "Накопительный"})
    assert second.status_code == 201
    assert second.json()["account_number"] != account["account_number"]
    path = f"/products/accounts/{account_id}/cards"
    first_card = await client.post(path, json={"card_type": "Дебетовая"})
    assert first_card.status_code == 201, first_card.text
    card = first_card.json()
    assert card["account_id"] == account_id
    assert card["status"] == "Активна"
    assert card["masked_number"].startswith("****")
    assert "card_number" not in card
    second_card = await client.post(path, json={"card_type": "Виртуальная"})
    assert second_card.status_code == 201
    requisites = f"/products/cards/{card['card_id']}/requisites"
    second_requisites = f"/products/cards/{second_card.json()['card_id']}/requisites"
    number1 = (await client.get(requisites)).json()["card_number"]
    number2 = (await client.get(second_requisites)).json()["card_number"]
    assert number1 != number2
    assert number1.startswith("000000")
    assert len((await client.get(path)).json()) == 2

    topup = await client.post(
        "/topups", json={"account_id": account_id, "amount": "1000.00"}
    )
    assert topup.status_code == 201, topup.text
    payment = await client.post(
        "/payments",
        json={
            "source_account_id": account_id,
            "card_id": card["card_id"],
            "recipient": "Учебный магазин",
            "recipient_bank": "Учебный банк",
            "amount": "100.00",
        },
    )
    assert payment.status_code == 201, payment.text
    transfer = await client.post(
        "/transfers",
        json={
            "source_account_id": account_id,
            "recipient": second.json()["account_id"],
            "transfer_type": "между своими счетами",
            "amount": "200.00",
        },
    )
    assert transfer.status_code == 201, transfer.text
    balance = await client.get(f"/products/accounts/{account_id}/balance")
    assert Decimal(balance.json()["balance"]) == Decimal("700.00")
    assert len((await client.get("/operations")).json()) == 4


async def test_creation_rejects_controlled_fields(client, second_client_obj):
    for data in (
        {"client_id": str(second_client_obj.client_id)},
        {"balance": "10000000"},
        {"status": "Активен"},
        {"account_number": "anything"},
        {"name": " "},
        {"currency": "BAD-CURRENCY"},
        {"tariff": "unknown"},
    ):
        assert (await client.post("/products/accounts", json=data)).status_code == 422
    assert (await client.get("/products/accounts")).json() == []


async def test_card_creation_rejects_foreign_and_invalid_accounts(
    client, session, products
):
    account, _, foreign, _, _ = products
    missing = f"/products/accounts/{uuid4()}/cards"
    foreign_path = f"/products/accounts/{foreign.account_id}/cards"
    own_path = f"/products/accounts/{account.account_id}/cards"
    assert (await client.post(missing, json={})).status_code == 404
    assert (await client.post(foreign_path, json={})).status_code == 404
    assert (
        await client.post(own_path, json={"account_id": str(foreign.account_id)})
    ).status_code == 422
    assert (
        await client.post(own_path, json={"card_type": "unknown"})
    ).status_code == 422
    assert (
        await client.post(own_path, json={"card_number": "1234"})
    ).status_code == 422
    assert (await client.post(own_path, json={"status": "Активна"})).status_code == 422
    cards = (await session.scalars(select(Card))).all()
    assert len(cards) == 2


@pytest.mark.parametrize("status", ["Закрыт", "Заблокирован"])
async def test_card_creation_requires_active_account(client, session, products, status):
    account, *_ = products
    account.status = status
    await session.commit()
    assert (
        await client.post(f"/products/accounts/{account.account_id}/cards", json={})
    ).status_code == 409


async def test_creation_is_visible_only_to_owner(client, authorize, second_client_obj):
    account = (await client.post("/products/accounts", json={})).json()
    path = f"/products/accounts/{account['account_id']}/cards"
    card = (await client.post(path, json={})).json()
    await authorize(second_client_obj)
    assert (await client.get("/products/accounts")).json() == []
    assert (await client.get(path)).status_code == 404
    assert (await client.get(f"/products/cards/{card['card_id']}")).status_code == 404
