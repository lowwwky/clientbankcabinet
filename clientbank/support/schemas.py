from typing import Literal
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: uuid.UUID | None = None


class ChatOut(BaseModel):
    request_id: uuid.UUID | None
    client_id: uuid.UUID
    model_config = ConfigDict(from_attributes=True)

    chat_id: uuid.UUID
    chat_type: str
    created_at: datetime
    status: str


class MessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=4000)


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    message_id: uuid.UUID
    chat_id: uuid.UUID
    sender_role: Literal["client", "operator"]
    sender: uuid.UUID
    text: str
    sent_at: datetime


class RequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=1)
    description: str = Field(min_length=1)
    faq_id: uuid.UUID | None = None
    operation_id: uuid.UUID | None = Field(
        None, description="Если оспаривается операция"
    )


class RequestUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=1)
    description: str = Field(min_length=1)


class RequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    request_id: uuid.UUID
    faq_id: uuid.UUID | None = None
    operation_id: uuid.UUID | None = None
    reason: str
    description: str
    status: str
    created_at: datetime
    assigned_employee_id: uuid.UUID | None
    assigned_employee_name: str | None
    dispute_result: str | None
    decision_text: str | None
    decided_at: datetime | None
    closed_at: datetime | None = None


class StatusIn(BaseModel):
    status: Literal["В работе", "Закрыто"]


RequestStatus = Literal["Создано", "В работе", "Закрыто"]


class DisputeIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    dispute_result: Literal["Удовлетворён", "Отклонён"]
    decision_text: str = Field(min_length=1, max_length=4000)


class EmployeeRequestOut(RequestOut):
    client_id: uuid.UUID
