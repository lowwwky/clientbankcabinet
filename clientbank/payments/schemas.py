import re
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

TransferType = Literal[
    "по номеру телефона",
    "по номеру карты",
    "между своими счетами",
    "по реквизитам",
    "по номеру договора",
]
Amount = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2)]
Recipient = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Bank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class TransferIn(BaseModel):
    transfer_type: TransferType
    source_account_id: UUID
    recipient: Recipient = Field(
        description="Телефон / номер карты / реквизиты / договор; для перевода между своими счетами — account_id счёта-получателя"
    )
    recipient_bank: Bank | None = Field(
        None, description="Обязателен, кроме перевода между своими счетами"
    )
    recipient_name: str | None = Field(None, max_length=200)
    amount: Amount
    message: str | None = Field(None, max_length=2000)
    card_id: UUID | None = Field(
        None, description="Карта списания, если операция выполняется картой"
    )

    @model_validator(mode="after")
    def validate_recipient(self):
        if self.transfer_type == "между своими счетами":
            try:
                destination_id = UUID(self.recipient)
            except ValueError:
                raise ValueError("Укажите UUID счёта-получателя")
            if destination_id == self.source_account_id:
                raise ValueError("Счета отправителя и получателя должны различаться")
        else:
            if self.recipient_bank is None:
                raise ValueError("Укажите банк получателя")
            if self.transfer_type == "по номеру телефона" and not re.fullmatch(
                r"\+?[0-9]{10,15}", self.recipient
            ):
                raise ValueError("Некорректный номер телефона")
            if self.transfer_type == "по номеру карты":
                number = self.recipient.replace(" ", "")
                if not re.fullmatch(r"[0-9]{13,19}", number):
                    raise ValueError("Некорректный номер карты")
                self.recipient = number
        return self


class TransferOut(BaseModel):
    operation_id: UUID
    transfer_id: UUID
    status: str
    amount: Decimal
    source_account_id: UUID
    recipient: str
    recipient_bank: str
    transfer_type: str
    date: datetime
    message: str | None = None
    description: str | None = None


class PaymentIn(BaseModel):
    source_account_id: UUID
    recipient: Recipient
    recipient_bank: Bank
    amount: Amount
    message: str | None = Field(None, max_length=2000)
    card_id: UUID | None = None


class TopupIn(BaseModel):
    account_id: UUID
    amount: Amount
    description: str | None = Field(None, max_length=2000)


class OperationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    operation_id: UUID
    source_account_id: UUID
    operation_type: str
    amount: Decimal
    date: datetime
    status: str
    description: str | None = None


class OperationStatusOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    operation_id: UUID
    status: str


class SummaryOut(BaseModel):
    year: int
    month: int
    income: Decimal
    expenses: Decimal


class FavoriteIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    payment_type: TransferType | None = None
    recipient_data: dict


class FavoriteOut(FavoriteIn):
    model_config = ConfigDict(from_attributes=True)

    favorite_id: UUID
    client_id: UUID


class RecentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    recipient_id: UUID
    phone: str
    name: str
    last_used_at: datetime
