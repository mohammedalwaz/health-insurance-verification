"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Backend runtime settings."""

    supabase_url: str = ""
    supabase_key: str = ""
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    port: int = 8000

    # Backend-managed JWT & Demo Admin settings
    jwt_secret: str = "change-me-in-env-jwt-secret"
    jwt_expire_hours: int = 24
    demo_admin_email: str = "admin@healthverify.demo"
    demo_admin_password: str = "Admin@12345"
    demo_admin_name: str = "System Administrator"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins(self) -> List[str]:
        """Parse comma-separated CORS origins."""
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
