import uuid
from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, computed_field


class ClientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    client_id: uuid.UUID
    last_name: str
    first_name: str
    middle_name: str | None = None
    birth_date: date
    phone: str
    email: str | None = None
    avatar_url: str | None = None

    @computed_field
    @property
    def age(self) -> int:
        today = date.today()
        had_birthday = (today.month, today.day) >= (
            self.birth_date.month,
            self.birth_date.day,
        )
        return today.year - self.birth_date.year - (0 if had_birthday else 1)


from pydantic import HttpUrl, field_validator


class ContactsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    phone: str | None = Field(None, pattern=r"^\+?[0-9]{10,15}$")
    email: EmailStr | None = Field(None, max_length=254)


class UpdateAvatar(BaseModel):
    avatar_url: HttpUrl | None

    @field_validator("avatar_url")
    @classmethod
    def validate_url(cls, value):
        if value and (len(str(value)) > 500 or value.username or value.password):
            raise ValueError("Нужна ссылка HTTP(S) без данных входа до 500 символов")
        return value


class DocumentTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str
    category: str


class DocumentIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    document_type: str = Field(max_length=200)
    series: str | None = Field(None, max_length=20)
    number: str = Field(max_length=20)
    issue_date: date
    issued_by: str | None = Field(None, max_length=300)


class DocumentOut(DocumentIn):
    model_config = ConfigDict(from_attributes=True)

    document_id: uuid.UUID
    client_id: uuid.UUID


class DocumentUpdate(BaseModel):
    document_type: str | None = Field(default=None, min_length=1, max_length=200)
    series: str | None = Field(default=None, min_length=1, max_length=20)
    number: str | None = Field(default=None, min_length=1, max_length=20)
    issue_date: date | None = None
    issued_by: str | None = Field(default=None, min_length=1, max_length=300)


class RelationIn(BaseModel):
    related_client_id: UUID
    relation_type: Literal["Родитель", "Ребёнок"] | None = None


class RelationOut(RelationIn):
    model_config = ConfigDict(from_attributes=True)

    relation_id: UUID
    client_id: UUID


class ProfileIn(BaseModel):
    last_name: str
    first_name: str
    middle_name: str | None = None
    birth_date: date
    phone: str
    email: EmailStr
