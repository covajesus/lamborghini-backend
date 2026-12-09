from pydantic import BaseModel, Field


class InstagramStatusRead(BaseModel):
    meta_configured: bool = False
    connected: bool = False
    page_id: str | None = None
    page_name: str | None = None
    ig_user_id: str | None = None
    ig_username: str | None = None
    connected_at: str | None = None
    app_id: str = ""
    config_id: str = ""
    preferred_page_id: str = ""
    has_app_secret: bool = False
    verify_token_set: bool = False
    redirect_uri: str = ""
    webhook_url: str = ""
    login_url: str = ""
    hint: str | None = None


class InstagramAuthUrlRead(BaseModel):
    url: str


class InstagramSetupUpdate(BaseModel):
    """Admin-editable Meta Instagram credentials (secrets stay server-side)."""

    app_id: str = Field(default="", max_length=80)
    app_secret: str = Field(default="", max_length=200)
    config_id: str = Field(default="", max_length=80)
    verify_token: str = Field(default="", max_length=120)
    page_id: str = Field(default="", max_length=80)


class InstagramPageTokenConnect(BaseModel):
    """Connect using a Page access token from Graph API Explorer / Business."""

    page_id: str = Field(min_length=5, max_length=80)
    page_access_token: str = Field(min_length=20, max_length=500)
    ig_user_id: str = Field(default="", max_length=80)
    ig_username: str = Field(default="", max_length=120)


class InstagramReplyBody(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
