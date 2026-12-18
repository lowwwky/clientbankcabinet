import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.models import Base


class Client(Base):
    __table_args__ = {"schema": "clients"}
    client_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    last_name: Mapped[str] = mapped_column(String(500))
    first_name: Mapped[str] = mapped_column(String(500))
    middle_name: Mapped[str | None] = mapped_column(String(500))
    birth_date: Mapped[date] = mapped_column(Date)
    phone: Mapped[str] = mapped_column(String(50), unique=True)
    email: Mapped[str | None] = mapped_column(String(500))
    avatar_url: Mapped[str | None] = mapped_column(String(500))


class DocumentType(Base):
    __table_args__ = {"schema": "clients"}
    name: Mapped[str] = mapped_column(String(200), primary_key=True)
    category: Mapped[str] = mapped_column(String(100))


class Document(Base):
    __table_args__ = {"schema": "clients"}
    document_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    client_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("clients.clients.client_id"), index=True
    )
    document_type: Mapped[str] = mapped_column(
        ForeignKey("clients.document_types.name")
    )
    legacy_type: Mapped[str | None] = mapped_column(String(200))
    series: Mapped[str | None] = mapped_column(String(20))
    number: Mapped[str] = mapped_column(String(20))
    issue_date: Mapped[date] = mapped_column(Date)
    issued_by: Mapped[str | None] = mapped_column(String(300))


class ClientRelation(Base):
    __table_args__ = {"schema": "clients"}
    relation_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    client_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("clients.clients.client_id"), index=True
    )
    related_client_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("clients.clients.client_id")
    )
    relation_type: Mapped[str] = mapped_column(String(50))
