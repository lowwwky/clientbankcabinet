import uuid
from uuid import UUID
from datetime import date

from fastapi_users import schemas
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ClientRead(schemas.BaseUser[UUID]):
    client_id: uuid.UUID


class ClientCreate(schemas.BaseUserCreate):
    client_id: uuid.UUID


from typing import Annotated
from pydantic import PastDate

Name = Annotated[
    str,
    Field(max_length=500, pattern=r"^[А-Яа-яЁёA-Za-z]+(?:[ '’-][А-Яа-яЁёA-Za-z]+)*$"),
]


class RegisterIn(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "last_name": "Иванов",
                "first_name": "Иван",
                "middle_name": "Иванович",
                "birth_date": "1995-05-15",
                "phone": "+79991234567",
                "email": "ivan@example.com",
                "password": "Example123!",
            }
        }
    )

    last_name: Name
    first_name: Name
    middle_name: Name | None = None
    birth_date: PastDate
    phone: str = Field(pattern=r"^\+?[0-9]{10,15}$")
    email: EmailStr
    password: str = Field(min_length=8)
