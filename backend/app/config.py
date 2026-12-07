"""Application configuration loaded exclusively from environment variables."""

from functools import lru_cache
from pathlib import Path
import secrets
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


def _is_placeholder(value: str) -> bool:
    v = (value or "").strip().lower()
    if not v:
        return True
    placeholders = (
        "your-project-ref",
        "your-supabase-anon-key",
        "your-supabase-service-role-key",
        "your-supabase-jwt-secret",
        "your-gemini-api-key",
        "changeme",
    )
    return any(p in v for p in placeholders)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database & auth mode: 'auto' (Supabase if configured, else SQLite), 'sqlite', or 'supabase'
    database_mode: str = "auto"
    sqlite_db_path: str = "data/spendsense.db"
    local_jwt_secret: str = ""

    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    chat_rate_limit_per_minute: int = 30
    chat_history_context_limit: int = 12
    gemini_timeout_seconds: float = 25.0

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return origins or ["http://localhost:5173", "http://127.0.0.1:5173"]

    @property
    def is_supabase_db_configured(self) -> bool:
        if self.database_mode.strip().lower() == "sqlite":
            return False
        return (
            not _is_placeholder(self.supabase_url)
            and not _is_placeholder(self.supabase_service_role_key)
        )

    @property
    def is_supabase_auth_configured(self) -> bool:
        if self.database_mode.strip().lower() == "sqlite":
            return False
        if not _is_placeholder(self.supabase_jwt_secret):
            return True
        return (
            not _is_placeholder(self.supabase_url)
            and (not _is_placeholder(self.supabase_anon_key) or not _is_placeholder(self.supabase_service_role_key))
        )

    @property
    def is_gemini_configured(self) -> bool:
        return not _is_placeholder(self.gemini_api_key) and bool(self.gemini_model.strip())

    def get_local_jwt_secret(self) -> str:
        if self.local_jwt_secret and not _is_placeholder(self.local_jwt_secret):
            return self.local_jwt_secret
        secret_file = Path(self.sqlite_db_path).expanduser().resolve().parent / ".local_jwt_secret"
        secret_file.parent.mkdir(parents=True, exist_ok=True)
        if secret_file.exists():
            stored = secret_file.read_text(encoding="utf-8").strip()
            if stored:
                return stored
        generated = secrets.token_urlsafe(48)
        secret_file.write_text(generated, encoding="utf-8")
        return generated


@lru_cache
def get_settings() -> Settings:
    return Settings()
