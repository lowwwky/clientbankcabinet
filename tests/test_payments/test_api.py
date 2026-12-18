from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from core.models import db_helper
from payments.models import Operation
from payments.main import app

TRANSFER_TYPE = "между своими счетами"
# Публичные URL сервиса.
BASE = ""


def own_transfer(source, destination, amount="10.25", **kwargs):
    return dict(
        transfer_type=TRANSFER_TYPE,
        source_account_id=str(source.account_id),
        recipient=str(destination.account_id),
        amount=amount,
        **kwargs,
    )


def external_transfer(source, **kwargs):
    return dict(
        transfer_type="по номеру телефона",
        source_account_id=str(source.account_id),
        recipient="+79995550101",
        recipient_bank="Тестовый банк",
        amount="10.25",
        **kwargs,
    )


async def test_guest_access(guest, payment_products):
    source, destination, _, _, _, _ = payment_products
    unknown = str(uuid4())
    req = [
        ("POST", BASE + "/transfers", own_transfer(source, destination)),
        (
            "POST",
            BASE + "/payments",
            dict(
                source_account_id=str(source.account_id),
                recipient="123",
                recipient_bank="Банк",
                amount="10",
            ),
        ),
        (
            "POST",
            BASE + "/topups",
            dict(account_id=str(source.account_id), amount="10"),
        ),
        ("GET", BASE + "/operations", None),
        ("GET", BASE + "/operations/summary", None),
        ("GET", BASE + "/operations/" + unknown, None),
        ("GET", BASE + "/operations/" + unknown + "/status", None),
        ("GET", BASE + "/favorites", None),
        ("POST", BASE + "/favorites", dict(name="Платеж", recipient_data={})),
        ("DELETE", BASE + "/favorites/" + unknown, None),
        ("GET", BASE + "/recipients/recently", None),
    ]
    for method, path, body in req:
        assert (await guest.request(method, path, json=body)).status_code == 401


async def test_own_transfer_history_and_summary(
    client, session, payment_products, second_client_obj
):
    source, destination, _, active, _, _ = payment_products
    response = await client.post(
        BASE + "/transfers",
        json=own_transfer(source, destination, card_id=str(active.card_id)),
    )
    assert response.status_code == 201, response.text
    receipt = response.json()
    assert receipt["status"] == "Успешно"
    assert Decimal(str(receipt["amount"])) == Decimal("10.25")
    assert source.balance == Decimal("89.75")
    assert destination.balance == Decimal("30.25")
    key = receipt["operation_id"]
    assert (await client.get(BASE + "/operations/" + key)).status_code == 200
    status = await client.get(BASE + "/operations/" + key + "/status")
    assert status.status_code == 200
    assert status.json()["status"] == "Успешно"
    response = await client.get(
        BASE + "/operations", params={"client_id": str(second_client_obj.client_id)}
    )
    assert response.status_code == 200
    assert {row["source_account_id"] for row in response.json()} == {
        str(source.account_id),
        str(destination.account_id),
    }
    filtered = await client.get(
        BASE + "/operations", params={"account_id": str(source.account_id), "limit": 1}
    )
    assert filtered.status_code == 200 and len(filtered.json()) == 1
    assert filtered.json()[0]["operation_id"] == key
    now = datetime.now(timezone.utc)
    summary = await client.get(
        BASE + "/operations/summary", params={"year": now.year, "month": now.month}
    )
    assert summary.status_code == 200
    assert Decimal(str(summary.json()["income"])) == Decimal("0")
    assert Decimal(str(summary.json()["expenses"])) == Decimal("0")


@pytest.mark.parametrize(
    "kind,recipient",
    [
        ("по номеру телефона", "+79995550101"),
        ("по номеру карты", "4111111111111111"),
        ("по реквизитам", "40800000000000000001"),
        ("по номеру договора", "ABC00001"),
    ],
)
async def test_external_transfer_simulation(client, payment_products, kind, recipient):
    source, _, _, _, _, _ = payment_products
    data = external_transfer(source)
    data.update(transfer_type=kind, recipient=recipient)
    res = await client.post(BASE + "/transfers", json=data)
    assert res.status_code == 201, res.text
    assert res.json()["status"] == "Успешно"
    assert source.balance == Decimal("89.75")


async def test_topup_payment_and_monthly_summary(client, payment_products):
    source, _, _, card, _, _ = payment_products
    res = await client.post(
        BASE + "/topups", json={"account_id": str(source.account_id), "amount": "25.50"}
    )
    assert res.status_code == 201, res.text
    assert source.balance == Decimal("125.50")
    res = await client.post(
        BASE + "/payments",
        json={
            "source_account_id": str(source.account_id),
            "recipient": "Коммунальные услуги",
            "recipient_bank": "Тестовый банк",
            "amount": "12.10",
            "card_id": str(card.card_id),
        },
    )
    assert res.status_code == 201, res.text
    assert source.balance == Decimal("113.40")
    now = datetime.now(timezone.utc)
    summary = await client.get(
        BASE + "/operations/summary", params={"year": now.year, "month": now.month}
    )
    assert summary.status_code == 200
    assert Decimal(str(summary.json()["income"])) == Decimal("25.50")
    assert Decimal(str(summary.json()["expenses"])) == Decimal("12.10")


async def test_denied_payment_and_transfer_no_balance_changes(
    client, session, payment_products
):
    source, destination, foreign, active, blocked, foreign_card = payment_products
    for data, code in [
        (own_transfer(source, destination, "100.01"), 409),
        (own_transfer(source, foreign), 404),
        (own_transfer(foreign, destination), 404),
        (own_transfer(source, source), 422),
        (own_transfer(source, destination, "0"), 422),
        (own_transfer(source, destination, "-1"), 422),
        (own_transfer(source, destination, card_id=str(blocked.card_id)), 409),
        (own_transfer(source, destination, card_id=str(foreign_card.card_id)), 404),
    ]:
        res = await client.post(BASE + "/transfers", json=data)
        assert res.status_code == code, res.text
        for account in (source, destination, foreign):
            await session.refresh(account)
        assert source.balance == Decimal("100.00")
        assert destination.balance == Decimal("20.00")
        assert foreign.balance == Decimal("500.00")
    await session.refresh(blocked)
    foreign_id = str(foreign.account_id)
    res = await client.post(
        BASE + "/payments",
        json={
            "source_account_id": str(source.account_id),
            "recipient": "Получатель",
            "recipient_bank": "Банк",
            "amount": "1",
            "card_id": str(blocked.card_id),
        },
    )
    assert res.status_code == 409
    assert (
        await client.post(
            BASE + "/topups", json={"account_id": foreign_id, "amount": "1"}
        )
    ).status_code == 404
    assert (
        await client.get(BASE + "/operations", params={"account_id": foreign_id})
    ).status_code == 404
    assert (await client.get(BASE + "/operations")).json() == []
    assert not (await session.scalars(select(Operation))).all()


async def test_card_limit_and_disabled_online_payment(
    client, session, payment_products
):
    source, _, _, card, _, _ = payment_products
    data = dict(
        source_account_id=str(source.account_id),
        recipient="Тест",
        recipient_bank="Банк",
        amount="10.01",
        card_id=str(card.card_id),
    )
    card.limit = Decimal("10.00")
    await session.commit()
    assert (await client.post(BASE + "/payments", json=data)).status_code == 409
    await session.refresh(card)
    card.limit = Decimal("20.00")
    card.internet_payments_enabled = False
    await session.commit()
    assert (await client.post(BASE + "/payments", json=data)).status_code == 409
    await session.refresh(source)
    assert source.balance == Decimal("100.00")


async def test_recent_recipients_favorites_and_hidden_operations(
    client, authorize, payment_products, second_client_obj
):
    source, _, _, _, _, _ = payment_products
    # Один и тот же телефон должен появиться один раз в списке недавних.
    for _ in range(2):
        response = await client.post(
            BASE + "/transfers",
            json=external_transfer(source, recipient_name="Тестовый получатель"),
        )
        assert response.status_code == 201
    operation_id = response.json()["operation_id"]
    recent = await client.get(BASE + "/recipients/recently")
    assert recent.status_code == 200
    assert len(recent.json()) == 1
    assert recent.json()[0]["phone"] == "+79995550101"
    favorite = await client.post(
        BASE + "/favorites",
        json={
            "name": "Получатель",
            "payment_type": "по номеру телефона",
            "recipient_data": {"phone": "+79995550101"},
        },
    )
    assert favorite.status_code == 201
    favorite_id = favorite.json()["favorite_id"]
    assert len((await client.get(BASE + "/favorites")).json()) == 1
    assert (await client.delete(BASE + "/favorites/" + favorite_id)).status_code == 204
    assert (await client.get(BASE + "/favorites")).json() == []
    favorite = await client.post(
        BASE + "/favorites",
        json={"name": "Новый", "recipient_data": {"phone": "+79995550101"}},
    )
    favorite_id = favorite.json()["favorite_id"]
    await authorize(second_client_obj)
    assert (await client.get(BASE + "/operations/" + operation_id)).status_code == 404
    assert (
        await client.get(BASE + "/operations/" + operation_id + "/status")
    ).status_code == 404
    assert (await client.get(BASE + "/operations")).json() == []
    assert (await client.get(BASE + "/recipients/recently")).json() == []
    assert (await client.get(BASE + "/favorites")).json() == []
    assert (await client.delete(BASE + "/favorites/" + favorite_id)).status_code == 404


async def test_independent_payments_app(client, session):
    async def override_session():
        yield session

    app.dependency_overrides[db_helper.session_getter] = override_session
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            cookies=client.cookies,
        ) as api:
            docs = await api.get("/docs")
            assert docs.status_code == 200 and "Swagger UI" in docs.text
            paths = (await api.get("/openapi.json")).json()["paths"]
            assert BASE + "/transfers" in paths
            assert BASE + "/operations" in paths
            assert not any("{client_id}" in path for path in paths)
            assert not any(
                path.startswith(
                    ("/products/", "/clients/", "/auth/", "/support/", "/faq")
                )
                for path in paths
            )
            assert (await api.get(BASE + "/operations")).status_code == 200
            api.cookies.clear()
            assert (await api.get(BASE + "/operations")).status_code == 401
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "mode,expected", [("reject", "Отклонено"), ("exception", "Ошибка")]
)
async def test_external_gateway_failure(
    client, session, payment_products, monkeypatch, mode, expected
):
    from payments import gateway

    source, _, _, _, _, _ = payment_products
    source_id = str(source.account_id)
    data = external_transfer(source)

    def gateway_failure(*args):
        if mode == "exception":
            raise RuntimeError("Учебный шлюз недоступен")
        return "Отклонено"

    monkeypatch.setattr(gateway, "send_transfer", gateway_failure)
    monkeypatch.setattr(gateway, "send_payment", gateway_failure)
    monkeypatch.setattr(gateway, "send_topup", gateway_failure)
    requests = [
        (BASE + "/transfers", data),
        (
            BASE + "/payments",
            {
                "source_account_id": source_id,
                "recipient": "Тестовый получатель",
                "recipient_bank": "Банк",
                "amount": "10.25",
            },
        ),
        (BASE + "/topups", {"account_id": source_id, "amount": "10.25"}),
    ]
    for path, body in requests:
        res = await client.post(path, json=body)
        assert res.status_code == 201, res.text
        assert res.json()["status"] == expected
        operation_id = res.json()["operation_id"]
        fetched = await client.get(BASE + "/operations/" + operation_id)
        assert fetched.status_code == 200 and fetched.json()["status"] == expected
        await session.refresh(source)
        assert source.balance == Decimal("100.00")
    assert (await client.get(BASE + "/recipients/recently")).json() == []
    assert len((await client.get(BASE + "/operations")).json()) == 3
    summary = (await client.get(BASE + "/operations/summary")).json()
    assert Decimal(str(summary["income"])) == Decimal("0")
    assert Decimal(str(summary["expenses"])) == Decimal("0")


async def test_invalid_recipient_precision_and_currency(
    client, session, payment_products
):
    source, destination, _, _, _, _ = payment_products
    for data in [
        external_transfer(source) | {"recipient": "bad-phone"},
        external_transfer(source) | {"recipient_bank": None},
        external_transfer(source)
        | {"transfer_type": "по номеру карты", "recipient": "123"},
        own_transfer(source, destination, "10.125"),
        own_transfer(source, destination) | {"recipient": "not-a-uuid"},
    ]:
        assert (await client.post(BASE + "/transfers", json=data)).status_code == 422
    destination.currency = "USD"
    await session.commit()
    assert (
        await client.post(BASE + "/transfers", json=own_transfer(source, destination))
    ).status_code == 422
    await session.refresh(source)
    await session.refresh(destination)
    assert source.balance == Decimal("100.00")
    assert destination.balance == Decimal("20.00")
    assert (await client.get(BASE + "/operations")).json() == []


async def test_account_with_blocked_status(client, session, payment_products):
    source, destination, _, _, _, _ = payment_products
    source.status = "Заблокирован"
    await session.commit()
    data = own_transfer(source, destination)
    source_id = str(source.account_id)
    assert (await client.post(BASE + "/transfers", json=data)).status_code == 409
    assert (
        await client.post(
            BASE + "/topups", json={"account_id": source_id, "amount": "1"}
        )
    ).status_code == 409
    await session.refresh(source)
    await session.refresh(destination)
    assert source.balance == Decimal("100.00")
    assert destination.balance == Decimal("20.00")
    assert (await client.get(BASE + "/operations")).json() == []
