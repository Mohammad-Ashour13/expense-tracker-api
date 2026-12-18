import pytest
from pydantic import ValidationError

from app.config import Settings

from .conftest import TEST_SECRET


def build(**overrides):
    values = {"database_url": "sqlite://", "secret_key": TEST_SECRET}
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_short_secret_key_is_rejected():
    with pytest.raises(ValidationError):
        build(secret_key="too-short")


def test_placeholder_secret_key_is_rejected():
    with pytest.raises(ValidationError):
        build(secret_key="change-me-" + "x" * 40)


def test_missing_secret_key_is_rejected(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="sqlite://")


def test_empty_invite_code_means_disabled():
    assert build(invite_code="").invite_code is None


def test_cors_origins_are_split_and_trimmed():
    settings = build(cors_origins=" http://a.com , http://b.com ,")
    assert settings.cors_origin_list == ["http://a.com", "http://b.com"]


def test_no_cors_origins_gives_empty_list():
    assert build().cors_origin_list == []
