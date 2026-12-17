from datetime import date
from decimal import Decimal

import pytest_asyncio

from core.models.products import Account, Card


@pytest_asyncio.fixture
async def payment_products(session, test_client_obj, second_client_obj):
    source = Account(
        client_id=test_client_obj.client_id,
        account_number="40800000000000000001",
        balance=Decimal("100.00"),
    )
    destination = Account(
        client_id=test_client_obj.client_id,
        account_number="40800000000000000002",
        balance=Decimal("20.00"),
    )
    foreign = Account(
        client_id=second_client_obj.client_id,
        account_number="40800000000000000003",
        balance=Decimal("500.00"),
    )
    session.add_all([source, destination, foreign])
    await session.flush()
    active_card = Card(
        account_id=source.account_id,
        card_number="4000000000001234",
        card_type="Дебетовая",
        expiration_date=date(2099, 1, 1),
    )
    blocked = Card(
        account_id=source.account_id,
        card_number="4000000000002345",
        card_type="Дебетовая",
        expiration_date=date(2099, 1, 1),
        status="Заблокирована",
    )
    foreign_card = Card(
        account_id=foreign.account_id,
        card_number="4000000000004567",
        card_type="Дебетовая",
        expiration_date=date(2099, 1, 1),
    )
    session.add_all([active_card, blocked, foreign_card])
    await session.commit()
    return source, destination, foreign, active_card, blocked, foreign_card
