from functools import lru_cache
from typing import List
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ALVoice Control"
    app_env: str = "production"
    app_secret_key: str = "change-this-secret-in-production-64-bytes-minimum-entropy-key"
    totp_encryption_key: str = ""
    database_url: str = "postgresql+psycopg://alvoice:alvoice@localhost:5432/alvoice_control"

    cookie_secure: bool = True
    session_cookie_name: str = "alvoice_sid"
    csrf_cookie_name: str = "alvoice_csrf"
    session_ttl_hours: int = 12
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

    @property
    def parsed_allowed_origins(self) -> List[str]:
        if not self.allowed_origins.strip():
            return []
        return [item.strip().rstrip("/") for item in self.allowed_origins.split(",") if item.strip()]

    @field_validator("session_ttl_hours")
    @classmethod
    def validate_ttl(cls, value: int) -> int:
        return max(1, min(value, 168))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
