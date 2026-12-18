import uuid
from datetime import datetime, timezone

from sqlalchemy import ForeignKey, String, Text, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column

from core.models import Base


class Faq(Base):
    __table_args__ = {"schema": "faq"}
    faq_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(Text)


class FaqVote(Base):
    __table_args__ = {"schema": "faq"}
    client_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    faq_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("faq.faqs.faq_id", ondelete="CASCADE"), primary_key=True
    )
    helpful: Mapped[bool]
