from functools import lru_cache
from typing import List
from urllib.parse import quote_plus
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PLACEHOLDER_SECRETS = {
    "",
    "replace-with-64-byte-hex-secret",
    "change-this-secret-in-production-64-bytes-minimum-entropy-key",
}
PLACEHOLDER_ORIGINS = {"https://voice.example.com", "http://voice.example.com"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ALVoice Control"
    app_env: str = "production"
    app_secret_key: str = ""
    jwt_secret: str = ""
    totp_encryption_key: str = ""

    database_url: str = ""
    db_host: str = "postgres"
    db_port: int = 5432
    db_name: str = "alvoice_control"
    db_user: str = "postgres"
    db_password: str = ""
    postgres_db: str = ""
    postgres_user: str = ""
    postgres_password: str = ""

    cookie_secure: bool = True
    session_cookie_name: str = "alvoice_sid"
    csrf_cookie_name: str = "alvoice_csrf"
    session_ttl_hours: int = 12
    persistent_session_days: int = 30
    mfa_challenge_ttl_seconds: int = 300
    allowed_origins: str = ""

    max_login_attempts: int = 5
    login_window_seconds: int = 600
    account_lockout_minutes: int = 15

    bridge_upstream_url: str = "http://tunnel:19443"
    bridge_shared_secret: str = ""
    bridge_timeout_seconds: float = 30.0

    authorized_keys_path: str = "/etc/alvoice-ssh/authorized_keys"
    tunnel_public_ssh_port: int = 2224
    tunnel_ssh_user: str = "alvoice_tunnel"

    voice_provider_api_key: str = ""
    tts_voice: str = "es-CO-SalomeNeural"
    tts_rate: str = "+12%"

    @model_validator(mode="after")
    def resolve_panel_fallbacks(self) -> "Settings":
        raw_secret = self.app_secret_key.strip()
        if raw_secret in PLACEHOLDER_SECRETS:
            candidate = self.jwt_secret.strip()
            self.app_secret_key = (
                candidate
                if len(candidate) >= 32
                else "alvoice-fallback-secret-override-with-jwt-or-app-secret-key-256b"
            )

        raw_db_url = self.database_url.strip()
        if not raw_db_url or "replace-db-password" in raw_db_url:
            user = (self.db_user or self.postgres_user or "postgres").strip()
            password = (self.db_password or self.postgres_password or "alvoice_db_pass").strip()
            host = (self.db_host or "postgres").strip()
            name = (self.db_name or self.postgres_db or "alvoice_control").strip()
            self.database_url = (
                f"postgresql+psycopg://{quote_plus(user)}:{quote_plus(password)}@{host}:{self.db_port}/{quote_plus(name)}"
            )
        return self

    @property
    def parsed_allowed_origins(self) -> List[str]:
        if not self.allowed_origins.strip():
            return []
        items = [item.strip().rstrip("/") for item in self.allowed_origins.split(",") if item.strip()]
        return [item for item in items if item not in PLACEHOLDER_ORIGINS]

    @field_validator("session_ttl_hours")
    @classmethod
    def validate_ttl(cls, value: int) -> int:
        return max(1, min(value, 168))

    @field_validator("persistent_session_days")
    @classmethod
    def validate_persistent_days(cls, value: int) -> int:
        return max(1, min(value, 90))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
