from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from cryptography.fernet import Fernet
from sqlalchemy.engine import make_url

class Settings(BaseSettings):
    app_name: str = "RANI API"
    environment: str = "development"
    database_url: str = "sqlite:///./omni_dev.db"
    migration_database_url: str = ""
    api_key: str = "dev-only-change-me"
    allow_dev_actor_header: bool = True
    app_secret: str = "dev-only-change-this-secret"
    credential_encryption_key: str = ""
    public_base_url: str = "http://localhost:8000"
    web_base_url: str = "http://localhost:3000"
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/v1/connections/gmail/callback"
    google_scopes: str = "https://www.googleapis.com/auth/gmail.readonly https://www.googleapis.com/auth/gmail.compose https://www.googleapis.com/auth/gmail.send"
    oidc_issuer: str = ""
    oidc_client_id: str = ""
    oidc_client_secret: str = ""
    oidc_redirect_uri: str = "http://localhost:8000/v1/auth/oidc/callback"
    whatsapp_app_secret: str = ""
    meta_graph_version: str = "v27.0"
    meta_app_id: str = ""
    meta_app_secret: str = ""
    meta_oauth_redirect_uri: str = "http://localhost:8000/v1/connections/meta/callback"
    webhook_verify_token: str = ""
    brevo_api_key: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_starttls: bool = True
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def validate_production_security(self):
        if self.environment.lower() == "production":
            problems = []
            if self.api_key == "dev-only-change-me" or len(self.api_key) < 32:
                problems.append("RANI_API_KEY must be a unique secret of at least 32 characters")
            if self.app_secret == "dev-only-change-this-secret" or len(self.app_secret) < 32:
                problems.append("RANI_APP_SECRET must be a unique secret of at least 32 characters")
            if self.allow_dev_actor_header:
                problems.append("RANI_ALLOW_DEV_ACTOR_HEADER must be false")
            if not self.database_url.startswith(("postgresql://", "postgresql+psycopg://")):
                problems.append("Production requires PostgreSQL")
            else:
                try:
                    database_url = make_url(self.database_url)
                    if not database_url.host or not database_url.database:
                        problems.append("Production PostgreSQL URL must include a host and database")
                    if not database_url.username or not database_url.password:
                        problems.append("Production PostgreSQL URL must include a dedicated username and password")
                    elif database_url.password in {"omni_dev_only_change_me", "postgres", "password", "changeme"} or len(database_url.password) < 16:
                        problems.append("Production PostgreSQL password must be unique and at least 16 characters")
                except Exception:
                    problems.append("Production PostgreSQL URL is invalid")
            if not self.public_base_url.startswith("https://"):
                problems.append("RANI_PUBLIC_BASE_URL must use HTTPS")
            if not self.web_base_url.startswith("https://"):
                problems.append("RANI_WEB_BASE_URL must use HTTPS")
            oidc_values = [self.oidc_issuer, self.oidc_client_id, self.oidc_client_secret]
            if any(oidc_values) and not all(oidc_values):
                problems.append("Google OIDC issuer, client ID, and client secret must be configured together")
            if self.oidc_issuer and not self.oidc_issuer.startswith("https://"):
                problems.append("RANI_OIDC_ISSUER must use HTTPS")
            if any(oidc_values) and not self.oidc_redirect_uri.startswith("https://"):
                problems.append("RANI_OIDC_REDIRECT_URI must use HTTPS when OIDC is enabled")
            if not self.brevo_api_key and not all((self.smtp_host, self.smtp_from, self.smtp_username, self.smtp_password)):
                problems.append("A Brevo API key or authenticated SMTP credentials and verified sender are required for password recovery")
            if not self.brevo_api_key and self.smtp_port not in (587, 2525):
                problems.append("RANI_SMTP_PORT must be 587 or 2525 when SMTP is used")
            if not self.brevo_api_key and not self.smtp_starttls:
                problems.append("RANI_SMTP_STARTTLS must be true when SMTP is used")
            if not self.credential_encryption_key:
                problems.append("RANI_CREDENTIAL_ENCRYPTION_KEY is required")
            else:
                try:
                    Fernet(self.credential_encryption_key.encode())
                except Exception:
                    problems.append("RANI_CREDENTIAL_ENCRYPTION_KEY must be a valid Fernet key")
            if problems:
                raise ValueError("Unsafe production configuration: " + "; ".join(problems))
        if self.environment.lower() != "production":
            oidc_values = [self.oidc_issuer, self.oidc_client_id, self.oidc_client_secret]
            if any(oidc_values) and not all(oidc_values):
                raise ValueError("OIDC requires issuer, client ID, and client secret together")
        if any((self.oidc_issuer, self.oidc_client_id, self.oidc_client_secret)) and not self.oidc_redirect_uri:
            raise ValueError("OIDC redirect URI is required when OIDC is configured")
        return self

settings = Settings()
