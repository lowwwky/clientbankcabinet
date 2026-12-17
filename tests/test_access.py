from uuid import uuid4
import pytest
from core.backend import get_jwt_strategy
from core.config import settings
from core.models import Faq
from core.models.support import FaqVote

BASE = "/support/requests"
FAQ = dict(question="How to pay?", answer="Open payments", category="Payments")


async def test_auth(guest):
    data = dict(
        first_name="Иван",
        last_name="Иванов",
        birth_date="1990-01-01",
        email="test@example.org",
        phone="1234567890",
        password="random-test",
    )
    assert (
        await guest.post("/auth/register", json=dict(data, first_name="123"))
    ).status_code == 422
    res = await guest.post("/auth/register", json=data)
    assert res.status_code == 201
    assert "password" not in res.text and not res.json()["is_superuser"]
    assert (await guest.post("/auth/register", json=data)).status_code == 400
    invalid = await guest.post("/auth/register", json=dict(data, password="secret"))
    assert invalid.status_code == 422 and "secret" not in invalid.text
    form = dict(username=data["email"], password="wrong")
    assert (await guest.post("/auth/login", data=form)).status_code == 400
    form["password"] = data["password"]
    res = await guest.post("/auth/login", data=form)
    assert res.status_code == 204 and not res.content
    assert "httponly" in res.headers["set-cookie"].lower()
    assert (await guest.get("/clients/me/info/")).json()["email"] == data["email"]
    old = guest.cookies.get("bank_refresh")
    guest.cookies.delete(settings.auth.cookie_name)
    assert (await guest.get("/clients/me/info/")).status_code == 401
    assert (await guest.post("/auth/refresh")).status_code == 204
    assert (await guest.get("/clients/me/info/")).status_code == 200
    new = guest.cookies.get("bank_refresh")
    assert old != new
    assert (
        await guest.post("/auth/refresh", headers={"cookie": f"bank_refresh={old}"})
    ).status_code == 401
    assert (await guest.post("/auth/logout")).status_code == 204
    assert (
        await guest.post("/auth/refresh", headers={"cookie": f"bank_refresh={new}"})
    ).status_code == 401
    assert (await guest.get("/clients/me/info/")).status_code == 401


async def test_tokens(guest, authorize, test_client_obj):
    user = await authorize(test_client_obj)
    strategy = get_jwt_strategy()
    strategy.lifetime_seconds = -10
    for token in ("bad", await strategy.write_token(user)):
        guest.cookies.set(settings.auth.cookie_name, token)
        assert (await guest.get("/faq")).status_code == 401


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "/auth/logout"),
        ("POST", "/auth/refresh"),
        ("GET", "/faq"),
        ("GET", BASE + "/all/"),
        ("GET", "/clients/me/info/"),
        ("DELETE", "/clients/me/delete"),
        ("PATCH", "/clients/me/photo/update/"),
        ("GET", "/clients/documents/all/"),
        ("POST", "/clients/documents/add/"),
        ("GET", "/clients/relations/all/"),
    ],
)
async def test_guest(guest, method, path):
    assert (await guest.request(method, path)).status_code == 401


async def test_profile(client, second_client_obj):
    res = await client.get(
        "/clients/me/info/", params={"client_id": str(second_client_obj.client_id)}
    )
    assert res.json()["client_id"] != str(second_client_obj.client_id)
    assert (
        await client.patch(
            "/clients/me/photo/update/",
            json={"avatar_url": "https://example.org/photo"},
        )
    ).status_code == 200
    assert (await client.delete("/clients/me/delete")).status_code == 204
    assert (await client.get("/clients/me/info/")).status_code == 401


async def test_documents(client, authorize, second_client_obj):
    base = "/clients/documents"
    data = dict(
        document_type="Паспорт РФ",
        series="1234",
        number="456789",
        issued_by="Bank",
        issue_date="2020-01-01",
    )
    res = await client.post(base + "/add/", json=data)
    assert res.status_code == 201
    param = "?document_id=" + res.json()["document_id"]
    assert (
        await client.patch(base + "/update/" + param, json={"number": "789123"})
    ).json()["number"] == "789123"
    assert (await client.delete(base + "/delete/" + param)).status_code == 204
    param = (
        "?document_id="
        + (await client.post(base + "/add/", json=data)).json()["document_id"]
    )
    await authorize(second_client_obj)
    assert (await client.get(base + "/all/")).json() == []
    assert (
        await client.patch(base + "/update/" + param, json={"number": "000"})
    ).status_code == 404
    assert (await client.delete(base + "/delete/" + param)).status_code == 404


async def test_relations(client, second_client_obj, session):
    from datetime import date

    second_client_obj.birth_date = date.today()
    await session.commit()
    data = dict(
        related_client_id=str(second_client_obj.client_id), relation_type="Ребёнок"
    )
    await client.post("/clients/relations/add/", json=data)
    assert len((await client.get("/clients/relations/all/")).json()) == 1
    assert (
        await client.request("DELETE", "/clients/relations/delete/", json=data)
    ).status_code == 200


async def test_manage(staff):
    res = await staff.post("/faq", json=FAQ)
    assert res.status_code == 201
    path = "/faq/" + res.json()["faq_id"]
    assert (await staff.put(path, json=dict(FAQ, answer="Updated"))).json()[
        "answer"
    ] == "Updated"
    assert (await staff.delete(path)).status_code == 204
    assert (await staff.get(path)).status_code == 404


async def test_faq(client, session, test_client_obj):
    item = Faq(**FAQ)
    session.add_all([item, Faq(question="Other", answer="No", category="Other")])
    await session.commit()
    path = "/faq/" + str(item.faq_id)
    assert (await client.get(path)).json()["question"] == FAQ["question"]
    assert len((await client.get("/faq?q=OPEN")).json()) == 1
    for method, url in [("POST", "/faq"), ("PUT", path), ("DELETE", path)]:
        assert (await client.request(method, url, json=FAQ)).status_code == 403
    for value in (True, False):
        assert (
            await client.put(path + "/vote", json={"helpful": value})
        ).status_code == 200
        assert (
            await session.get(FaqVote, (test_client_obj.client_id, item.faq_id))
        ).helpful is value
    assert (
        await client.put("/faq/" + str(uuid4()) + "/vote", json={"helpful": True})
    ).status_code == 404


async def test_other_client(client, authorize, second_client_obj):
    data = dict(reason="Payment", description="Error")
    res = await client.post(BASE + "/open/", json=data)
    path = BASE + "/" + res.json()["request_id"]
    await authorize(second_client_obj)
    assert (await client.get(path)).status_code == 404
    assert (await client.get(BASE + "/all/")).json() == []
    assert (await client.patch(path + "/update/", json=data)).status_code == 404


async def test_support(client, session, authorize, second_client_obj):
    item = Faq(**FAQ)
    session.add(item)
    await session.commit()
    data = dict(reason="Payment", description="Error")
    assert (
        await client.post(BASE + "/open/", json=dict(data, faq_id=str(uuid4())))
    ).status_code == 404
    res = await client.post(BASE + "/open/", json=dict(data, faq_id=str(item.faq_id)))
    assert res.status_code == 201 and res.json()["status"] == "Создано"
    path = BASE + "/" + res.json()["request_id"]
    assert (await client.get(path)).json()["faq_id"] == str(item.faq_id)
    assert (
        await client.patch(path + "/update/", json=dict(data, reason="New"))
    ).json()["reason"] == "New"
    assert len((await client.get(BASE + "/all/")).json()) == 1

    async def change(value):
        return await client.patch(path + "/status", json={"status": value})

    assert (await change("В работе")).status_code == 403
    await authorize(second_client_obj, True)
    assert (await client.get(BASE + "/all/")).json() == []
    assert (await client.get(path)).status_code == 404
    assert (await client.patch(path + "/update/", json=data)).status_code == 404
    assert (await change("Закрыто")).status_code == 422
    assert (await change("В работе")).status_code == 422
    assert (
        await client.patch(
            "/support/employees/requests/" + res.json()["request_id"] + "/assign"
        )
    ).json()["status"] == "В работе"
    assert (await change("Закрыто")).json()["closed_at"]
    assert (await change("В работе")).status_code == 422


@pytest.mark.parametrize("name", ["auth", "clients", "faq", "support"])
def test_openapi(name):
    from importlib import import_module

    paths = import_module(name + ".main").app.openapi()["paths"]
    assert paths and all(
        path.startswith("/" + name) and "{client_id}" not in path for path in paths
    )
