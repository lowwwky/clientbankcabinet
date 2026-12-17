from datetime import date
from decimal import Decimal

import pytest_asyncio

from core.models.products import Account, Card


@pytest_asyncio.fixture
async def products(session, test_client_obj, second_client_obj):
    first = Account(
        client_id=test_client_obj.client_id,
        account_number="40700000000000000001",
        name="Основной",
        balance=Decimal("100.00"),
    )
    second = Account(
        client_id=test_client_obj.client_id,
        account_number="40700000000000000002",
        balance=Decimal("50.00"),
    )
    foreign = Account(
        client_id=second_client_obj.client_id,
        account_number="40700000000000000003",
        balance=Decimal("500.00"),
    )
    session.add_all([first, second, foreign])
    await session.flush()
    card = Card(
        account_id=first.account_id,
        card_number="4000000000001234",
        card_type="Дебетовая",
        expiration_date=date(2099, 1, 1),
    )
    foreign_card = Card(
        account_id=foreign.account_id,
        card_number="4000000000005678",
        card_type="Дебетовая",
        expiration_date=date(2099, 1, 1),
    )
    session.add_all([card, foreign_card])
    await session.commit()
    return first, second, foreign, card, foreign_card
