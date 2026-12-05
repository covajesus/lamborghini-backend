from pydantic import BaseModel, ConfigDict, Field


class TaxonomyCreate(BaseModel):
    id: int | None = None
    slug: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=120)
    sort_order: int = Field(default=0, ge=0)
    active: bool = True


class TaxonomyUpdate(BaseModel):
    slug: str | None = Field(default=None, min_length=1, max_length=80)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    sort_order: int | None = Field(default=None, ge=0)
    active: bool | None = None


class TaxonomyRead(TaxonomyCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
