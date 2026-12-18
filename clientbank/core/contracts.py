from enum import StrEnum
from uuid import UUID
from decimal import Decimal
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


class UserRole(StrEnum):
    CLIENT = "client"
    SUPPORT_OPERATOR = "support_operator"
    BANK_EMPLOYEE = "bank_employee"
    ADMIN = "admin"


class Identity(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    client_id: UUID
    role: UserRole
    is_admin: bool


class Movement(BaseModel):
    account_id: UUID
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    kind: Literal["transfer", "credit", "debit"]
    destination_id: UUID | None = None
    card_id: UUID | None = None


class OperationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    operation_id: UUID
    source_account_id: UUID
    operation_type: str
    amount: Decimal
    date: datetime
    status: str
    description: str | None = None
