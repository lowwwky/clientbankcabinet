from decimal import Decimal
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from core.models import db_helper
from products.main import app


async def test_guest_access(guest, products):
    account, _, _, card, _ = products
    account_url = f"/products/accounts/{account.account_id}"
    card_url = f"/products/cards/{card.card_id}"
    requests = [
        ("GET", "/products/accounts"),
        ("GET", account_url),
        ("GET", account_url + "/balance"),
        ("GET", account_url + "/requisites"),
        ("GET", account_url + "/tariff"),
        ("GET", account_url + "/statement"),
        ("GET", account_url + "/cards"),
        ("GET", card_url),
        ("GET", card_url + "/requisites"),
        ("POST", card_url + "/block"),
        ("POST", card_url + "/freeze"),
        ("POST", card_url + "/unfreeze"),
        ("POST", card_url + "/reissue"),
        ("PATCH", card_url + "/settings"),
        ("PATCH", card_url + "/limit"),
        ("PATCH", card_url + "/pin"),
    ]
    for method, url in requests:
        assert (await guest.request(method, url)).status_code == 401


async def test_account_access_and_masking(client, products, second_client_obj):
    account, second, foreign, card, foreign_card = products
    res = await client.get("/products/accounts", params={"client_id": str(second_client_obj.client_id)})
    assert res.status_code == 200
    assert {row["account_id"] for row in res.json()} == {str(account.account_id), str(second.account_id)}

    path = f"/products/accounts/{account.account_id}"
    detail = await client.get(path)
    assert detail.status_code == 200
    assert len(detail.json()["cards"]) == 1
    assert detail.json()["cards"][0]["masked_number"].endswith("1234")
    assert card.card_number not in detail.text

    balance = await client.get(path + "/balance")
    assert balance.status_code == 200
    assert Decimal(str(balance.json()["balance"])) == Decimal("100.00")
    assert (await client.get(path + "/requisites")).status_code == 200
    assert (await client.get(path + "/tariff")).status_code == 200
    assert (await client.get(path + "/statement")).status_code == 200
    assert [item["card_id"] for item in (await client.get(path + "/cards")).json()] == [str(card.card_id)]

    card_path = f"/products/cards/{card.card_id}"
    card_res = await client.get(card_path)
    assert card_res.status_code == 200
    assert card.card_number not in card_res.text
    assert (await client.get(card_path + "/requisites")).status_code == 200

    foreign_path = f"/products/accounts/{foreign.account_id}"
    for suffix in ("", "/balance", "/requisites", "/tariff", "/statement", "/cards"):
        assert (await client.get(foreign_path + suffix)).status_code == 404
    assert (await client.get(f"/products/accounts/{uuid4()}")).status_code == 404

    foreign_card_path = f"/products/cards/{foreign_card.card_id}"
    assert (await client.get(foreign_card_path)).status_code == 404
    assert (await client.get(foreign_card_path + "/requisites")).status_code == 404
    for action in ("block", "freeze", "unfreeze", "reissue"):
        assert (await client.post(foreign_card_path + "/" + action)).status_code == 404
    assert (await client.patch(foreign_card_path + "/settings", json={"limit": "10"})).status_code == 404
    assert (await client.patch(foreign_card_path + "/limit", json={"limit": "10"})).status_code == 404
    assert (await client.patch(foreign_card_path + "/pin", json={"pin": "1234"})).status_code == 404


async def test_card_status_and_settings(client, products):
    _, _, _, card, _ = products
    path = f"/products/cards/{card.card_id}"
    assert (await client.post(path + "/freeze")).json()["status"] == "Заморожена"
    assert (await client.post(path + "/freeze")).status_code == 409
    assert (await client.post(path + "/unfreeze")).json()["status"] == "Активна"
    assert (await client.post(path + "/unfreeze")).status_code == 409
    res = await client.patch(path + "/settings", json={"internet_payments_enabled": False, "cash_withdrawal_enabled": False})
    assert res.status_code == 200
    assert res.json()["internet_payments_enabled"] is False
    assert res.json()["cash_withdrawal_enabled"] is False
    res = await client.patch(path + "/limit", json={"limit": "12.34"})
    assert res.status_code == 200
    assert Decimal(str(res.json()["limit"])) == Decimal("12.34")
    assert (await client.patch(path + "/limit", json={"limit": "-1"})).status_code == 422
    assert (await client.patch(path + "/settings", json={})).status_code == 400
    assert (await client.patch(path + "/pin", json={"pin": "1234"})).status_code == 204
    assert card.pin_hash and card.pin_hash != "1234"
    assert (await client.patch(path + "/pin", json={"pin": "9999"})).status_code == 400
    assert (await client.patch(path + "/pin", json={"pin": "9999", "old_pin": "0000"})).status_code == 403
    assert (await client.patch(path + "/pin", json={"pin": "9999", "old_pin": "1234"})).status_code == 204
    assert "pin_hash" not in (await client.get(path)).json()
    assert (await client.post(path + "/block")).json()["status"] == "Заблокирована"
    assert (await client.patch(path + "/settings", json={"limit": "1"})).status_code == 409
    assert (await client.post(path + "/unfreeze")).status_code == 409


async def test_reissue_card(client, products):
    _, _, _, card, _ = products
    old_id = str(card.card_id)
    path = f"/products/cards/{old_id}"
    res = await client.post(path + "/reissue")
    assert res.status_code == 201
    replacement = res.json()
    assert replacement["card_id"] != old_id
    assert replacement["account_id"] == str(card.account_id)
    assert card.card_number not in res.text
    assert (await client.get("/products/cards/" + replacement["card_id"])).status_code == 200
    old = await client.get(path)
    assert old.status_code == 200
    assert old.json()["status"] in ("Закрыта", "Заблокирована")


async def test_standalone_products_app(client, session, products):
    # Это другой объект ASGI-приложения, созданный в products/main.py.
    async def override_session():
        yield session

    app.dependency_overrides[db_helper.session_getter] = override_session
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test", cookies=client.cookies) as api:
            docs = await api.get("/docs")
            assert docs.status_code == 200 and "Swagger UI" in docs.text
            spec = (await api.get("/openapi.json")).json()
            assert spec["paths"] and all(path.startswith("/products/") and "{client_id}" not in path for path in spec["paths"])
            assert (await api.get("/products/accounts")).status_code == 200
            api.cookies.clear()
            assert (await api.get("/products/accounts")).status_code == 401
    finally:
        app.dependency_overrides.clear()


async def test_statement_uses_payments_service(client, session, products, test_client_obj, monkeypatch):
    from datetime import datetime, timezone
    from unittest.mock import AsyncMock

    from payments import service as payments_service
    from payments.schemas import OperationOut

    account, _, _, _, _ = products
    operation = OperationOut(
        operation_id=uuid4(),
        source_account_id=account.account_id,
        operation_type="Пополнение",
        amount=Decimal("15.00"),
        date=datetime.now(timezone.utc),
        status="Успешно",
    )
    fetch = AsyncMock(return_value=[operation])
    monkeypatch.setattr(payments_service, "list_operations", fetch)
    response = await client.get(f"/products/accounts/{account.account_id}/statement", params={"limit": 10, "offset": 2})
    assert response.status_code == 200
    assert response.json()[0]["operation_id"] == str(operation.operation_id)
    fetch.assert_awaited_once_with(session, test_client_obj.client_id, account.account_id, 10, 2)
