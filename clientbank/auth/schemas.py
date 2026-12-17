import uuid
from uuid import UUID
from datetime import date

from fastapi_users import schemas
from pydantic import BaseModel,EmailStr,Field

class ClientRead(schemas.BaseUser[UUID]):
     client_id: uuid.UUID

class ClientCreate(schemas.BaseUserCreate):
    client_id: uuid.UUID

class RegisterIn(BaseModel):
    last_name: str = Field(min_length=1,max_length=500)
    first_name: str = Field(min_length=1,max_length=500)
    middle_name: str | None = Field(None, max_length=500)
    birth_date: date
    phone: str = Field(pattern=r"^\+?\d{10,15}$")
    email: EmailStr
    password: str = Field(min_length=8)