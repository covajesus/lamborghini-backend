from pydantic import BaseModel, ConfigDict, Field


class ProductReviewCreate(BaseModel):
    id: int | None = None
    product_slug: str = Field(min_length=1, max_length=160)
    author: str = Field(min_length=1, max_length=120)
    rating: int = Field(ge=1, le=5)
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(min_length=1)
    reviewed_at: str = Field(min_length=1, max_length=40)
    active: bool = True


class ProductReviewUpdate(BaseModel):
    product_slug: str | None = Field(default=None, min_length=1, max_length=160)
    author: str | None = Field(default=None, min_length=1, max_length=120)
    rating: int | None = Field(default=None, ge=1, le=5)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    body: str | None = Field(default=None, min_length=1)
    reviewed_at: str | None = Field(default=None, min_length=1, max_length=40)
    active: bool | None = None


class ProductReviewRead(ProductReviewCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
