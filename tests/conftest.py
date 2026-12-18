import os
import secrets

os.environ["APP_CONFIG__AUTH__SECRET"] = secrets.token_hex(32)
os.environ["APP_CONFIG__AUTH__LIFETIME_SECONDS"] = "3600"
os.environ["APP_CONFIG__DB__URL"] = "postgresql+asyncpg://localhost:1/disabled"
os.environ["APP_CONFIG__AUTH__COOKIE_SECURE"] = "false"

from sqlalchemy import event
from auth.backend import get_jwt_strategy
from core.config import settings
from auth.models import ClientCredential
import pytest_asyncio
from datetime import date
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine


from main import main_app
from core.models import Base
from clients.models import Client
from core.models import db_helper


@pytest_asyncio.fixture
async def session(monkeypatch):
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        execution_options={
            "schema_translate_map": {
                n: None
                for n in ["auth", "clients", "support", "payments", "products", "faq"]
            }
        },
    )

    @event.listens_for(engine.sync_engine, "connect")
    def enable_fk(connection, record):
        connection.execute("PRAGMA foreign_keys=ON")

    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with AsyncSession(engine, expire_on_commit=False) as session:
            from clients.models import DocumentType

            session.add_all(
                DocumentType(name=n, category=c)
                for n, c in {
                    "Паспорт РФ": "Удостоверения личности",
                    "Загранпаспорт": "Удостоверения личности",
                    "СНИЛС": "Госуслуги",
                    "ИНН": "Госуслуги",
                    "Свидетельство о рождении": "Удостоверения личности",
                }.items()
            )
            await session.commit()
            from core import http

            async def local_session():
                yield session

            monkeypatch.setitem(
                main_app.dependency_overrides, db_helper.session_getter, local_session
            )
            monkeypatch.setattr(http, "transport", ASGITransport(app=main_app))
            yield session
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def guest(session):
    async def override_session():
        yield session

    main_app.dependency_overrides[db_helper.session_getter] = override_session
    try:
        async with AsyncClient(
            transport=ASGITransport(app=main_app), base_url="http://test"
        ) as c:
            yield c
    finally:
        main_app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def authorize(session, guest):
    async def login(person, staff=False):
        user = ClientCredential(
            client_id=person.client_id,
            email=f"{person.client_id}@example.org",
            hashed_password="unused",
            is_superuser=staff,
        )
        session.add(user)
        await session.commit()
        guest.cookies.clear()
        guest.cookies.set(
            settings.auth.cookie_name, await get_jwt_strategy().write_token(user)
        )
        return user

    return login


@pytest_asyncio.fixture
async def client(guest, authorize, test_client_obj):
    await authorize(test_client_obj)
    return guest


@pytest_asyncio.fixture
async def staff(guest, authorize, second_client_obj):
    await authorize(second_client_obj, True)
    return guest


@pytest_asyncio.fixture
async def test_client_obj(session):
    obj = Client(
        last_name="Иванов",
        first_name="Иван",
        birth_date=date(1990, 1, 1),
        phone="+79990000000",
    )
    session.add(obj)
    await session.commit()
    return obj


@pytest_asyncio.fixture
async def second_client_obj(session):
    client = Client(
        last_name="Петров",
        first_name="Пётр",
        birth_date=date(1992, 5, 10),
        phone="+79990000001",
    )
    session.add(client)
    await session.commit()
    return client
