from app.core.config import Settings
from app.services.instagram_meta import (
    DEFAULT_IG_USER_ID,
    DEFAULT_PAGE_ID,
    _connection_payload,
    build_auth_url,
    connection_status,
    meta_configured,
    resolve_meta_credentials,
    verify_webhook_challenge,
)


class _FakeSettingsRepo:
    def __init__(self, rows: dict[str, str]) -> None:
        self._rows = rows

    def list(self):
        return [
            type("Row", (), {"key": key, "value": value})()
            for key, value in self._rows.items()
        ]


def test_meta_configured_from_settings_repo() -> None:
    repo = _FakeSettingsRepo(
        {
            "meta_app_id": "123",
            "meta_app_secret": "secret",
            "meta_instagram_config_id": "2526079661217354",
        }
    )
    settings = Settings(
        meta_app_id="",
        meta_app_secret="",
        meta_redirect_uri="https://api.example.com/api/v1/instagram/callback",
        public_api_base_url="https://api.example.com/api/v1",
    )
    assert meta_configured(repo, settings) is True
    status = connection_status(repo, settings)
    assert status["meta_configured"] is True
    assert status["config_id"] == "2526079661217354"
    assert "instagram/webhook" in status["webhook_url"]
    url = build_auth_url(settings_repo=repo, settings=settings)
    assert "client_id=123" in url
    assert "config_id=2526079661217354" in url


def test_resolve_meta_credentials_defaults_known_page_and_ig() -> None:
    creds = resolve_meta_credentials(None, Settings(meta_app_id="1", meta_app_secret="2"))
    assert creds["page_id"] == DEFAULT_PAGE_ID
    assert creds["ig_user_id"] == DEFAULT_IG_USER_ID


def test_inbox_upsert_and_page_rows() -> None:
    from app.services import instagram_inbox as inbox

    inbox._inbox_cache = None
    inbox.INBOX_FILE = inbox.INBOX_FILE.parent / "instagram_inbox_test.json"
    if inbox.INBOX_FILE.exists():
        inbox.INBOX_FILE.unlink()

    item = inbox.ingest_inbound(
        item_type="comment",
        external_id="comment:abc",
        text="Hola",
        author_id="99",
        author_username="cliente",
        thread_id="media1",
        meta_comment_id="abc",
        media_id="media1",
    )
    assert item["status"] == "pending"
    rows = inbox.list_inbox_page()
    assert len(rows) == 1
    assert rows[0]["text"] == "Hola"
    assert inbox.delete_inbox_item_local(item["id"]) is True
    if inbox.INBOX_FILE.exists():
        inbox.INBOX_FILE.unlink()
    inbox._inbox_cache = None


def test_connection_payload_fills_defaults() -> None:
    payload = _connection_payload(
        page_id=DEFAULT_PAGE_ID,
        page_name="",
        page_access_token="token",
        user_access_token="token",
        ig_user_id="",
        ig_username="",
        auth_mode="preferred_page_forced",
    )
    assert payload["page_id"] == DEFAULT_PAGE_ID
    assert payload["ig_user_id"] == DEFAULT_IG_USER_ID
    assert payload["ig_username"] == "lamborghinichile"
    assert payload["auth_mode"] == "preferred_page_forced"


def test_webhook_challenge_requires_matching_token() -> None:
    repo = _FakeSettingsRepo({"meta_webhook_verify_token": "lamborghini-verify"})
    assert (
        verify_webhook_challenge(
            mode="subscribe",
            token="lamborghini-verify",
            challenge="99",
            settings_repo=repo,
            settings=Settings(),
        )
        == "99"
    )
    assert (
        verify_webhook_challenge(
            mode="subscribe",
            token="wrong",
            challenge="99",
            settings_repo=repo,
            settings=Settings(),
        )
        is None
    )
