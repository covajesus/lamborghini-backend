from pydantic import BaseModel, ConfigDict, Field


class FaqCreate(BaseModel):
    id: str | None = None
    topic: str = Field(min_length=1, max_length=120)
    question: str = Field(min_length=1, max_length=255)
    answer: str = Field(min_length=1)
    sort_order: int = Field(default=0, ge=0)
    active: bool = True


class FaqUpdate(BaseModel):
    topic: str | None = Field(default=None, min_length=1, max_length=120)
    question: str | None = Field(default=None, min_length=1, max_length=255)
    answer: str | None = Field(default=None, min_length=1)
    sort_order: int | None = Field(default=None, ge=0)
    active: bool | None = None


class FaqRead(FaqCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str
