"""Запускается только в контейнере миграций после успешного upgrade."""

import asyncio
import os
import re
import asyncpg
from core.config import settings


async def grant():
    db = await asyncpg.connect(
        str(settings.db.url).replace("postgresql+asyncpg://", "postgresql://", 1)
    )
    try:
        async with db.transaction():
            for service in "auth clients faq support products payments".split():
                role = f"cabinet_{service}"
                password = os.environ[service.upper() + "_DB_PASSWORD"]
                if not re.fullmatch("[a-f0-9]{64}", password):
                    raise ValueError(f"Проверьте пароль БД {service}")
                if not await db.fetchval(
                    "SELECT 1 FROM pg_roles WHERE rolname=$1", role
                ):
                    await db.execute(f"CREATE ROLE {role} LOGIN PASSWORD '{password}'")
                await db.execute(f"GRANT USAGE ON SCHEMA {service} TO {role}")
                await db.execute(
                    f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {service} TO {role}"
                )
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(grant())
