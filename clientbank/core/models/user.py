import uuid
from datetime import datetime

from fastapi_users_db_sqlalchemy import (
    SQLAlchemyBaseUserTableUUID,
    SQLAlchemyUserDatabase,
)
from sqlalchemy import ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from typing_extensions import TYPE_CHECKING

from core.models import Base

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession
    from core.models.clients import Client


from enum import StrEnum
from sqlalchemy import Enum


class UserRole(StrEnum):
    CLIENT = "client"
    SUPPORT_OPERATOR = "support_operator"
    BANK_EMPLOYEE = "bank_employee"
    ADMIN = "admin"


class ClientCredential(Base, SQLAlchemyBaseUserTableUUID):

    role: Mapped[UserRole] = mapped_column(
        Enum(
            UserRole,
            native_enum=False,
            values_callable=lambda roles: [r.value for r in roles],
        ),
        default=UserRole.CLIENT,
        server_default="client",
    )

    @property
    def is_admin(self) -> bool:
        return self.is_superuser or self.role == UserRole.ADMIN

    client_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("clients.client_id"),
        unique=True,
        nullable=False,
    )
    failed_attempts: Mapped[int] = mapped_column(default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    client: Mapped["Client"] = relationship(back_populates="credential")

    @classmethod
    def get_db(cls, session: "AsyncSession"):
        return SQLAlchemyUserDatabase(session, ClientCredential)


class RefreshSession(Base):
    digest: Mapped[str] = mapped_column(primary_key=True)
    credential_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("client_credentials.id", ondelete="CASCADE")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
