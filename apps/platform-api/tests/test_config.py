from __future__ import annotations

import pytest

from app.config import Settings

VALID_SECRET = "s" * 48
VALID_PASSWORD = "strong-test-password"


def make_settings(**overrides) -> Settings:
    values = {
        "environment": "test",
        "jwt_secret": VALID_SECRET,
        "admin_password": VALID_PASSWORD,
        "password_iterations": 100_000,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_valid_explicit_security_settings_pass():
    make_settings().validate_security()


@pytest.mark.parametrize("secret", ["", "short", "change-me-locally", "s" * 31])
def test_missing_or_weak_jwt_secret_is_rejected(secret):
    with pytest.raises(RuntimeError, match="FORGEOPS_JWT_SECRET"):
        make_settings(jwt_secret=secret).validate_security()


@pytest.mark.parametrize("password", ["", "short", "change-me-locally", "local-dev-password"])
def test_short_or_default_admin_password_is_rejected(password):
    settings = make_settings(admin_password=password)
    if password == "":
        # An existing deployment may omit the seed password once users exist.
        settings.validate_security()
        return
    with pytest.raises(RuntimeError, match="FORGEOPS_ADMIN_PASSWORD"):
        settings.validate_security()


def test_create_app_fails_fast_without_jwt_secret(tmp_path):
    from app.main import create_app

    settings = make_settings(
        database_path=tmp_path / "platform.db",
        jwt_secret="",
    )
    with pytest.raises(RuntimeError, match="FORGEOPS_JWT_SECRET"):
        create_app(settings)


def test_create_app_rejects_invalid_database_url(tmp_path):
    from app.main import create_app

    settings = make_settings(
        database_path=tmp_path / "platform.db",
        database_url="mysql://localhost/forgeops",
    )
    with pytest.raises(RuntimeError, match="FORGEOPS_DATABASE_URL"):
        create_app(settings)
