from app.core.config import Settings
from app.services.instagram_meta import (
    build_auth_url,
    connection_status,
    meta_configured,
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
