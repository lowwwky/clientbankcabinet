from decimal import Decimal

import pytest
from fastapi import HTTPException

from payments.models import Operation
from payments import service
from support.service import get_operation_for_client
from support.schemas import RequestIn


async def test_operation_ownership_helper_and_support(
    session, payment_products, test_client_obj, second_client_obj
):
    source, _, foreign, _, _, _ = payment_products
    own = Operation(
        source_account_id=source.account_id,
        operation_type="Платёж",
        amount=Decimal("5.00"),
        status="Успешно",
    )
    other = Operation(
        source_account_id=foreign.account_id,
        operation_type="Платёж",
        amount=Decimal("10.00"),
        status="Успешно",
    )
    session.add_all([own, other])
    await session.commit()
    owner = test_client_obj.client_id
    fetched = await service.get_operation(session, owner, own.operation_id)
    assert fetched.operation_id == own.operation_id
    items = await service.list_operations(session, owner)
    assert [item.operation_id for item in items] == [own.operation_id]
    with pytest.raises(HTTPException) as exc:
        await service.get_operation(session, owner, other.operation_id)
    assert exc.value.status_code == 404
    with pytest.raises(HTTPException) as exc:
        await service.get_operation(
            session, second_client_obj.client_id, own.operation_id
        )
    assert exc.value.status_code == 404

    def request(operation):
        return RequestIn(
            reason="Платеж",
            description="Уточнение",
            operation_id=operation.operation_id,
        )

    fetched = await get_operation_for_client(session, owner, request(own))
    assert fetched.operation_id == own.operation_id
    with pytest.raises(HTTPException) as exc:
        await get_operation_for_client(session, owner, request(other))
    assert exc.value.status_code == 404


async def test_support_delegates_operation_lookup(
    monkeypatch, session, test_client_obj
):
    from unittest.mock import AsyncMock
    from uuid import uuid4

    from support import service as support_service

    operation_id = uuid4()
    result = object()
    lookup = AsyncMock(return_value=result)
    monkeypatch.setattr(support_service, "get_payment_operation_for_client", lookup)
    data = RequestIn(
        reason="Платеж", description="Уточнение", operation_id=operation_id
    )
    fetched = await support_service.get_operation_for_client(
        session, test_client_obj.client_id, data
    )
    assert fetched is result
    lookup.assert_awaited_once_with(session, test_client_obj.client_id, operation_id)
