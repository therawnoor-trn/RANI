import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError
from app.core.config import Settings

def valid_production_settings(**overrides):
    values = {
        "environment": "production",
        "database_url": "postgresql+psycopg://rani:" + "d" * 32 + "@db/rani",
        "api_key": "a" * 48,
        "allow_dev_actor_header": False,
        "app_secret": "b" * 48,
        "credential_encryption_key": Fernet.generate_key().decode(),
        "public_base_url": "https://api.example.com",
        "web_base_url": "https://app.example.com",
        "smtp_host": "smtp-relay.brevo.com",
        "smtp_port": 587,
        "smtp_username": "brevo-smtp-user",
        "smtp_password": "brevo-smtp-secret",
        "smtp_from": "accounts@mail.example.com",
        "smtp_starttls": True,
        "oidc_issuer": "https://accounts.google.com",
        "oidc_client_id": "rani-production",
        "oidc_client_secret": "c" * 48,
        "oidc_redirect_uri": "https://api.example.com/v1/auth/oidc/callback",
    }
    values.update(overrides)
    return values

def test_valid_production_configuration_is_accepted():
    settings = Settings(**valid_production_settings())
    assert settings.environment == "production"

def test_email_password_production_can_run_without_google_oidc():
    settings = Settings(**valid_production_settings(
        oidc_issuer="", oidc_client_id="", oidc_client_secret="", oidc_redirect_uri=""
    ))
    assert settings.environment == "production"
    assert settings.oidc_issuer == ""

def test_partial_google_oidc_configuration_is_rejected():
    with pytest.raises(ValidationError, match="OIDC issuer, client ID, and client secret must be configured together"):
        Settings(**valid_production_settings(oidc_client_id=""))

@pytest.mark.parametrize("override", [
    {"api_key": "dev-only-change-me"},
    {"app_secret": "dev-only-change-this-secret"},
    {"allow_dev_actor_header": True},
    {"database_url": "sqlite:///./prod.db"},
    {"database_url": "postgresql+psycopg://omni:omni_dev_only_change_me@db/omni"},
    {"database_url": "postgresql+psycopg://rani:short@db/rani"},
    {"database_url": "postgresql+psycopg:///rani"},
    {"public_base_url": "http://api.example.com"},
    {"web_base_url": "http://app.example.com"},
    {"credential_encryption_key": ""},
    {"credential_encryption_key": "not-a-fernet-key"},
    {"oidc_issuer": "http://accounts.google.com"},
    {"oidc_redirect_uri": "http://api.example.com/v1/auth/oidc/callback"},
    {"smtp_host": ""},
    {"smtp_username": ""},
    {"smtp_password": ""},
    {"smtp_from": ""},
    {"smtp_port": 465},
    {"smtp_starttls": False},
])
def test_unsafe_production_configuration_is_rejected(override):
    with pytest.raises(ValidationError, match="Unsafe production configuration"):
        Settings(**valid_production_settings(**override))

def test_development_defaults_remain_usable():
    settings = Settings(environment="development")
    assert settings.allow_dev_actor_header is True


def test_neon_generated_postgres_password_is_accepted():
    values = valid_production_settings(
        database_url="postgresql+psycopg://rani:A1b2C3d4E5f6G7h8@db/rani"
    )
    assert Settings(**values).environment == "production"
