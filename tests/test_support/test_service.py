import pytest
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock
from fastapi import HTTPException

from faq.service import list_faq
from support.service import open_request


async def test_category_faq_empty():
    result = MagicMock()
    result.all.return_value = []
    session = AsyncMock()
    session.scalars.return_value = result

    assert await list_faq(session=session, category="Карты") == []


async def test_create_request_operation_not_found(session):
    db = AsyncMock()
    db.get.return_value = None
    data = SimpleNamespace(operation_id=uuid4())

    with pytest.raises(HTTPException) as error:
        await open_request(session=db, client_id=uuid4(), data=data)

    assert error.value.status_code == 404
