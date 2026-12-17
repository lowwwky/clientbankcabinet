from decimal import Decimal

import pytest
from fastapi import HTTPException

from products import service


async def test_ownership_helpers(session, products, test_client_obj):
    account, second, foreign, card, foreign_card = products
    owner = test_client_obj.client_id
    assert {a.account_id for a in await service.list_accounts(session, owner)} == {account.account_id, second.account_id}
    assert (await service.get_own_account(session, account.account_id, owner)).account_id == account.account_id
    found_card, found_account = await service.get_own_card(session, card.card_id, owner)
    assert found_card.card_id == card.card_id and found_account.account_id == account.account_id

    with pytest.raises(HTTPException) as exc:
        await service.get_own_account(session, foreign.account_id, owner)
    assert exc.value.status_code == 404
    with pytest.raises(HTTPException) as exc:
        await service.get_own_card(session, foreign_card.card_id, owner)
    assert exc.value.status_code == 404


async def test_balance_helpers_without_internal_commit(session, products, test_client_obj):
    account, second, _, card, _ = products
    owner = test_client_obj.client_id
    first_id, second_id, card_id = account.account_id, second.account_id, card.card_id
    await service.debit_account(session, first_id, owner, Decimal("10.12"), card_id=card_id)
    await service.credit_account(session, second_id, owner, Decimal("10.12"))
    assert (await service.get_own_account(session, first_id, owner)).balance == Decimal("89.88")
    assert (await service.get_own_account(session, second_id, owner)).balance == Decimal("60.12")
    await session.rollback()
    # Изменения не должны быть зафиксированы функциями продуктов.
    assert (await service.get_own_account(session, first_id, owner)).balance == Decimal("100.00")
    assert (await service.get_own_account(session, second_id, owner)).balance == Decimal("50.00")


async def test_transfer_ownership_and_funds(session, products, test_client_obj):
    account, second, foreign, card, foreign_card = products
    owner = test_client_obj.client_id
    for target_id, amount, code in [
        (foreign.account_id, Decimal("10"), 404),
        (second.account_id, Decimal("101"), 409),
        (account.account_id, Decimal("10"), 422),
    ]:
        with pytest.raises(HTTPException) as exc:
            await service.transfer_between_own_accounts(session, account.account_id, target_id, owner, amount)
        assert exc.value.status_code == code
        assert account.balance == Decimal("100.00")
    with pytest.raises(HTTPException) as exc:
        await service.debit_account(session, account.account_id, owner, Decimal("1"), card_id=foreign_card.card_id)
    assert exc.value.status_code == 404
    card.status = "Заблокирована"
    await session.flush()
    with pytest.raises(HTTPException) as exc:
        await service.debit_account(session, account.account_id, owner, Decimal("1"), card_id=card.card_id)
    assert exc.value.status_code == 409
    assert account.balance == Decimal("100.00")
