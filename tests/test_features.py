import pytest
from uuid import uuid4
from datetime import date
from sqlalchemy import select
from auth.models import ClientCredential
from clients.models import Client
from auth.models import UserRole
from core.dependencies import require_bank_employee
from fastapi import HTTPException


@pytest.fixture
async def actor(client, session):
    return await session.scalar(select(ClientCredential))


@pytest.mark.parametrize(
    "role,code", [(r, 201 if r == UserRole.ADMIN else 403) for r in UserRole]
)
async def test_roles(client, actor, session, role, code):
    actor.role = role
    await session.commit()
    assert (
        await client.post("/faq", json=dict(question="Q", answer="A", category="C"))
    ).status_code == code
    if role in (UserRole.ADMIN, UserRole.BANK_EMPLOYEE):
        assert await require_bank_employee(actor) == actor
    else:
        with pytest.raises(HTTPException):
            await require_bank_employee(actor)


async def test_avatar(guest, authorize, test_client_obj):
    path = "/clients/me/photo/"
    assert (await guest.delete(path)).status_code == 401
    user = await authorize(test_client_obj)
    for url in ["photo", "ftp://example.com", "https://example.org/" + "a" * 500]:
        assert (
            await guest.patch(path + "update/", json={"avatar_url": url})
        ).status_code == 422
    for url in ["https://example.com/a", None, "http://example.org/a"]:
        assert (await guest.patch(path + "update/", json={"avatar_url": url})).json()[
            "avatar_url"
        ] == url
    assert (await guest.delete(path)).json()["avatar_url"] is None
    for data in [{"phone": "１２３４５６７８９０"}, {"email": "bad"}]:
        assert (await guest.patch("/clients/me/update/", json=data)).status_code == 422
    assert (
        await guest.patch("/clients/me/update/", json={"email": "new@example.org"})
    ).status_code == 200
    assert user.email != "new@example.org"


DOC = "/clients/documents/"


async def test_catalog(guest, authorize, test_client_obj, second_client_obj):
    for path in ["types/", "main/"]:
        assert (await guest.get(DOC + path)).status_code == 401
    await authorize(test_client_obj)
    assert len((await guest.get(DOC + "types/")).json()) == 5
    data = dict(document_type="СНИЛС", number="1" * 11, issue_date="2020-01-01")
    for change in [
        dict(document_type="Other"),
        dict(number="123"),
        dict(series="123"),
        dict(document_type="Паспорт РФ", number="123456"),
    ]:
        assert (await guest.post(DOC + "add/", json=data | change)).status_code == 422
    obj = (await guest.post(DOC + "add/", json=data)).json()
    path = DOC + obj["document_id"]
    assert (await guest.get(path)).json() == obj
    assert (await guest.get(DOC + "main/")).json() == [obj]
    assert (
        await guest.patch(
            DOC + "update/?document_id=" + obj["document_id"], json={"number": "bad"}
        )
    ).status_code == 422
    assert (await guest.get(path)).json() == obj
    await authorize(second_client_obj)
    assert (await guest.get(path)).status_code == 404


@pytest.mark.parametrize(
    "name,series,n",
    [
        ("Загранпаспорт", "12", 7),
        ("ИНН", None, 12),
        ("Свидетельство о рождении", "IV-АБ", 6),
    ],
)
async def test_formats(client, test_client_obj, session, name, series, n):
    data = dict(
        document_type=name,
        series=series,
        number="1" * n,
        issued_by="МВД" if series else None,
        issue_date=str(date.today()),
    )
    if name.startswith("Свид"):
        assert (await client.post(DOC + "add/", json=data)).status_code == 422
        test_client_obj.birth_date = date.today()
        await session.commit()
    assert (await client.post(DOC + "add/", json=data)).status_code == 201


async def test_relation_age(client, test_client_obj, second_client_obj, session):
    body = dict(
        related_client_id=str(second_client_obj.client_id), relation_type="Ребёнок"
    )
    path = "/clients/relations/add/"
    assert (await client.post(path, json=body)).status_code == 422
    # В БД дата обязательна. Имитируем неполную запись без изменения таблицы.
    second_client_obj.birth_date = None
    with session.no_autoflush:
        response = await client.post(path, json=body)
    assert response.status_code == 422 and "дату рождения" in response.text
    second_client_obj.birth_date = date(1992, 1, 1)
    test_client_obj.birth_date = date.today()
    await session.commit()
    assert (
        await client.post(path, json=dict(body, relation_type="Родитель"))
    ).status_code == 201


async def test_categories(guest, authorize, test_client_obj, session):
    from faq.models import Faq

    assert (await guest.get("/faq/categories")).status_code == 401
    await authorize(test_client_obj)
    session.add_all(Faq(question="Q", answer="A", category=c) for c in ["B", "A", "A"])
    await session.commit()
    assert (await guest.get("/faq/categories")).json() == ["A", "B"]


EMP = "/support/employees/requests/"
REQ = "/support/requests/"
BODY = {"reason": "Вопрос", "description": "Описание"}
CLOSE = {"status": "Закрыто"}
DECISION = {"dispute_result": "Отклонён", "decision_text": "Проверено"}


@pytest.mark.parametrize("role", [UserRole.CLIENT, UserRole.BANK_EMPLOYEE])
async def test_denied(client, actor, session, role):
    actor.role = role
    await session.commit()
    key = str(uuid4())
    for suffix in ["", "new/", "my/", key]:
        assert (await client.get(EMP + suffix)).status_code == 403
    for action, body in [("assign", {}), ("status", CLOSE), ("dispute", DECISION)]:
        assert (
            await client.patch(EMP + key + "/" + action, json=body)
        ).status_code == 403


@pytest.mark.parametrize("role", [UserRole.SUPPORT_OPERATOR, UserRole.ADMIN])
async def test_queue(client, session, authorize, second_client_obj, role):
    key = (await client.post(REQ + "open/", json=BODY)).json()["request_id"]
    op = await authorize(second_client_obj)
    op.role = role
    await session.commit()
    path = EMP + key
    for suffix in ["", "new/", "?status=Создано"]:
        assert (await client.get(EMP + suffix)).json()[0]["request_id"] == key
    assert (await client.get(path)).status_code == 200
    assert (await client.get(EMP + str(uuid4()))).status_code == 404
    assert (await client.patch(path + "/assign")).json()[
        "assigned_employee_name"
    ] == "Пётр Петров"
    assert (await client.patch(path + "/assign")).status_code == 422
    assert len((await client.get(EMP + "my/")).json()) == 1
    assert (await client.get(EMP + "new/")).json() == []
    assert (await client.patch(path + "/dispute", json=DECISION)).status_code == 422
    other = Client(
        first_name="Ира",
        last_name="Тест",
        birth_date=date(1990, 1, 1),
        phone="1234567890",
    )
    session.add(other)
    await session.commit()
    user = await authorize(other)
    user.role = UserRole.SUPPORT_OPERATOR
    await session.commit()
    assert (await client.patch(path + "/status", json=CLOSE)).status_code == 403
    user.role = UserRole.ADMIN
    await session.commit()
    res = await client.patch(path + "/status", json=CLOSE)
    assert res.json()["assigned_employee_id"] == str(op.id)


async def test_dispute(client, actor, session, test_client_obj, monkeypatch):
    from support.employees import employees_service
    from support.models import SupportRequest
    from unittest.mock import AsyncMock

    actor.role = UserRole.SUPPORT_OPERATOR
    await session.commit()
    # Подменяем только чтение спора, не создавая банковскую операцию.
    item = SupportRequest(
        request_id=uuid4(),
        client_id=test_client_obj.client_id,
        operation_id=uuid4(),
        status="В работе",
        assigned_employee_id=actor.id,
        created_at=date.today(),
        **BODY
    )
    monkeypatch.setattr(employees_service, "get_request", AsyncMock(return_value=item))
    path = EMP + str(item.request_id)
    assert (await client.patch(path + "/status", json=CLOSE)).status_code == 422
    assert (await client.patch(path + "/dispute", json=DECISION)).json()["decided_at"]
    assert (await client.patch(path + "/dispute", json=DECISION)).status_code == 422
    assert (await client.patch(path + "/status", json=CLOSE)).json()[
        "status"
    ] == "Закрыто"


@pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.SUPPORT_OPERATOR])
async def test_chat(
    guest, session, authorize, test_client_obj, second_client_obj, role
):
    base = "/support/chats/"
    staff = "/support/employees/chats/"
    assert (await guest.get(base)).status_code == 401
    first = await authorize(test_client_obj)
    key = (await guest.post(REQ + "open/", json=BODY)).json()["request_id"]
    obj = (await guest.post(base, json={"request_id": key})).json()
    assert obj["request_id"] == key
    suffix = obj["chat_id"] + "/messages"
    body = dict(text="Привет")
    assert (await guest.post(base + suffix, json=body)).json()[
        "sender_role"
    ] == "client"
    assert (await guest.get(staff)).status_code == 403
    assert (await guest.get(staff + suffix)).status_code == 403
    assert (await guest.post(staff + suffix, json=body)).status_code == 403
    op = await authorize(second_client_obj)
    op.role = role
    await session.commit()
    assert (await guest.get(base)).json() == []
    assert (await guest.post(base, json={"request_id": key})).status_code == 404
    assert (await guest.get(base + suffix)).status_code == 404
    assert (await guest.post(base + suffix, json=body)).status_code == 404
    assert len((await guest.get(staff)).json()) == 1
    assert len((await guest.get(staff + suffix)).json()) == 1
    assert (await guest.post(staff + suffix, json={"text": "Ответ"})).json()[
        "sender"
    ] == str(op.id)
    from core.config import settings
    from auth.backend import get_jwt_strategy

    guest.cookies.set(
        settings.auth.cookie_name, await get_jwt_strategy().write_token(first)
    )
    assert [m["sender_role"] for m in (await guest.get(base + suffix)).json()] == [
        "client",
        "operator",
    ]
