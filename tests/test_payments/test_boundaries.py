from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from core.http import call
from core.models import Base
from payments.models import Operation
from payments import service
from products.models import MovementReceipt


def test_foreign_keys_stay_in_schema():
    assert {t.schema for t in Base.metadata.tables.values()} == {
        "clients",
        "auth",
        "payments",
        "products",
        "faq",
        "support",
    }
    for table in Base.metadata.tables.values():
        for fk in table.foreign_keys:
            assert fk.column.table.schema == table.schema


async def test_replay_and_cancel(client, payment_products):
    source, dest, *_ = payment_products
    path = f"/products/internal/movements/{uuid4()}"
    body = dict(
        kind="transfer",
        account_id=str(source.account_id),
        destination_id=str(dest.account_id),
        amount="5.00",
    )
    assert (await client.post(path, json=body)).status_code == 403

    async def send(url):
        await call("products", url, owner=source.client_id, method="POST", data=body)

    await send(path)
    await send(path)
    assert (source.balance, dest.balance) == (95, 25)
    await send(path + "/cancel")
    await send(path + "/cancel")
    assert (source.balance, dest.balance) == (100, 20)
    with pytest.raises(HTTPException) as error:
        await send(path)
    assert error.value.status_code == 409


async def test_lost_reply(client, session, payment_products, monkeypatch):
    source, dest, *_ = payment_products

    async def lost(service_name, path, **kwargs):
        result = await call(service_name, path, **kwargs)
        if "/movements/" in path and not path.endswith("/cancel"):
            assert (await session.scalar(select(Operation))).status == "В обработке"
            raise HTTPException(503, "Потерян ответ")
        return result

    monkeypatch.setattr(service, "call", lost)
    response = await client.post(
        "/transfers",
        json=dict(
            transfer_type=service.OWN_TRANSFER,
            source_account_id=str(source.account_id),
            recipient=str(dest.account_id),
            amount="5.00",
        ),
    )
    assert response.status_code == 503
    assert (source.balance, dest.balance) == (100, 20)
    assert (await session.scalar(select(MovementReceipt))).cancelled
    assert (await session.scalar(select(Operation))).status == "Ошибка"


async def test_profile_with_accounts_is_protected(client, payment_products):
    assert (await client.delete("/clients/me/delete")).status_code == 409
    assert (await client.get("/clients/me/info/")).status_code == 200
