from typing import AsyncGenerator, Any

from sqlalchemy.ext.asyncio import create_async_engine,async_scoped_session, async_sessionmaker, AsyncSession
from asyncio import current_task

from core.config import settings

class DatabaseHelper:
    def __init__(
        self,
        url: str,
        echo: bool = False,
        echo_pool: bool = False,
        max_overflow: int = 10,
        pool_size: int = 5,
        ):
        self.engine = create_async_engine(
            url=url, hide_parameters=True,
            echo=echo,
            echo_pool=echo_pool,
            pool_size = pool_size,
            max_overflow=max_overflow,
        )
        self.session_factory = async_sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

    async def dispose(self) -> None:
        await self.engine.dispose()

    def get_scoped_session(self):
        session = async_scoped_session(
            session_factory=self.session_factory,
            scopefunc=current_task,
        )
        return session

    async def session_getter(self) -> AsyncGenerator[AsyncSession,None]:
        async with self.session_factory() as session:
            yield session

    async def scoped_session_dependency(self) -> AsyncGenerator[async_scoped_session[AsyncSession], Any]:
        session = self.get_scoped_session()
        yield session

db_helper = DatabaseHelper(
    url=str(settings.db.url),
    echo=settings.db.echo,
    echo_pool=settings.db.echo_pool,
    pool_size = settings.db.pool_size,
    max_overflow=settings.db.max_overflow,
)