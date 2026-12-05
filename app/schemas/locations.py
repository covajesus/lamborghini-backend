from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    sort_order: int = 0
    active: bool = True


class CommuneRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    region_id: int
    slug: str
    name: str
    sort_order: int = 0
    active: bool = True


class StreetSuggestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    commune_id: int
    street: str
    active: bool = True


class CustomerAddressCreate(BaseModel):
    email: EmailStr
    recipient_name: str = Field(min_length=1, max_length=160)
    phone: str = Field(default="", max_length=60)
    street: str = Field(min_length=1, max_length=255)
    region_id: int = Field(gt=0)
    commune_id: int = Field(gt=0)
    label: str = Field(default="", max_length=120)
    is_default: bool = False


class CustomerAddressRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    recipient_name: str
    phone: str = ""
    street: str
    region_id: int
    commune_id: int
    label: str = ""
    is_default: bool = False
    created_at: str = ""
    active: bool = True
    region_name: str = ""
    commune_name: str = ""


class CustomerAddressDefaultBody(BaseModel):
    email: EmailStr
