from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class FaqIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    question: str = Field(min_length=1)
    answer: str = Field(min_length=1)
    category: str = Field(min_length=1)


class FaqOut(FaqIn):
    model_config = ConfigDict(from_attributes=True)
    faq_id: UUID


class Vote(BaseModel):
    helpful: bool
