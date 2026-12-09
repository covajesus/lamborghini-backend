from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Lamborghini Colección API"
    api_prefix: str = "/api/v1"
    debug: bool = True
    secret_key: str = "change-me-in-production-lamborghini-coleccion"
    access_token_expire_minutes: int = 60 * 12
    admin_email: str = "admin@example.com"
    admin_password: str = "Admin123!"
    database_url: str = "mysql+pymysql://root@127.0.0.1:3306/lb"
    persistence: str = "sql"
    cors_origins: list[str] = [
        "http://localhost:5180",
        "http://localhost:5181",
        "http://127.0.0.1:5180",
        "http://127.0.0.1:5181",
        "https://lamborghinichile.cl",
        "https://www.lamborghinichile.cl",
        "https://lamborghini-chile.web.app",
        "https://lamborghini-admin.web.app",
        "https://admin.lamborghinichile.cl",
    ]

    # Payment gateway credentials (Checkout Flex provider). Mode comes from admin settings.
    # Sandbox key from Checkout Flex integration guide (revalidate with provider before go-live).
    payment_gateway_flex_api_key: str = "mKaTZ4yBm3rVFapqNctziKCvXsjD6fDO"
    payment_gateway_flex_orders_url_sandbox: str = (
        "https://api-pasarela-sandbox.mcdesaqa.cl/payment-gateway/v1/orders"
    )
    payment_gateway_flex_orders_url_live: str = (
        "https://api.pasarela.multicaja.cl/payment-gateway/v1/orders"
    )
    payment_gateway_flex_script_url_sandbox: str = (
        "https://sandbox.mcdesaqa.cl/pagos/checkout-flex/v1/main.min.js"
    )
    payment_gateway_flex_script_url_live: str = "https://klap.cl/pagos/checkout-flex/v1/main.min.js"
    payment_gateway_flex_methods: str = "tarjetas"
    storefront_base_url: str = "http://localhost:5180"
    public_api_base_url: str = "http://127.0.0.1:7776/api/v1"
    email_public_base_url: str = "https://lamborghinichile.cl"
    payment_status_poll_seconds: int = 90

    # Transactional email (SMTP). Leave smtp_host empty to log-only / no-op in local.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    smtp_from_email: str = "info@lamborghinichile.cl"
    smtp_from_name: str = "Lamborghini Colección"
    smtp_reply_to: str = "info@lamborghinichile.cl"

    # Meta / Instagram (CRM). Secrets may also live in admin settings (group meta).
    graph_api_version: str = "v21.0"
    meta_app_id: str = ""
    meta_app_secret: str = ""
    meta_instagram_config_id: str = "2526079661217354"
    meta_facebook_page_id: str = ""
    meta_webhook_verify_token: str = ""
    meta_redirect_uri: str = "https://api.lamborghinichile.cl/api/v1/instagram/callback"
    meta_admin_redirect: str = "https://admin.lamborghinichile.cl/crm/instagram"


@lru_cache
def get_settings() -> Settings:
    """
    Return cached application settings.

    @return: Settings singleton instance
    """
    return Settings()
