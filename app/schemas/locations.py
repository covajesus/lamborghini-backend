from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    slug: str
    name: str
    sort_order: int = 0
    active: bool = True


class CommuneRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    region_id: str
    slug: str
    name: str
    sort_order: int = 0
    active: bool = True


class StreetSuggestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    commune_id: str
    street: str
    active: bool = True


class CustomerAddressCreate(BaseModel):
    email: EmailStr
    recipient_name: str = Field(min_length=1, max_length=160)
    phone: str = Field(default="", max_length=60)
    street: str = Field(min_length=1, max_length=255)
    region_id: str = Field(min_length=1, max_length=64)
    commune_id: str = Field(min_length=1, max_length=64)
    label: str = Field(default="", max_length=120)
    is_default: bool = False


class CustomerAddressRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    recipient_name: str
    phone: str = ""
    street: str
    region_id: str
    commune_id: str
    label: str = ""
    is_default: bool = False
    created_at: str = ""
    active: bool = True
    region_name: str = ""
    commune_name: str = ""


class CustomerAddressDefaultBody(BaseModel):
    email: EmailStr
