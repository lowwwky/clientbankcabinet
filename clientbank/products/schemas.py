from datetime import date
from decimal import Decimal
from uuid import UUID
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints, field_validator


class AccountCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)] | None = None
    currency: str = Field("RUB", pattern=r"^[A-Z]{3}$")
    tariff: Literal["standard", "pro", "business"] = "standard"


class CardCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    card_type: Literal["Дебетовая", "Кредитная", "Виртуальная"] = "Дебетовая"


class CardOut(BaseModel):
    card_id: UUID
    account_id: UUID
    masked_number: str
    card_type: str
    expiration_date: date
    status: str
    internet_payments_enabled: bool
    cash_withdrawal_enabled: bool
    limit: Decimal


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    account_id: UUID
    client_id: UUID
    account_number: str
    name: str | None = None
    balance: Decimal
    currency: str
    tariff: str
    status: str


class AccountDetailOut(AccountOut):
    cards: list[CardOut] = Field(default_factory=list)


class AccountBalanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    account_id: UUID
    balance: Decimal
    currency: str


class AccountRequisitesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    account_id: UUID
    account_number: str
    currency: str


class AccountTariffOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    account_id: UUID
    tariff: str


class CardRequisitesOut(BaseModel):
    card_number: str
    expiration_date: date
    account_number: str


class CardSettingsIn(BaseModel):
    internet_payments_enabled: bool | None = None
    cash_withdrawal_enabled: bool | None = None
    limit: Decimal | None = Field(None, ge=0, max_digits=18, decimal_places=2)


class CardLimitIn(BaseModel):
    limit: Decimal = Field(ge=0, max_digits=18, decimal_places=2)


class CardPinIn(BaseModel):
    pin: SecretStr
    old_pin: SecretStr | None = None

    @field_validator("pin", "old_pin")
    @classmethod
    def validate_pin(cls, value: SecretStr | None):
        if value is not None:
            pin = value.get_secret_value()
            if not (len(pin) == 4 and pin.isascii() and pin.isdigit()):
                raise ValueError("ПИН-код должен содержать четыре цифры")
        return value
