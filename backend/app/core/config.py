from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "Appzeon Project Management API"
    app_env: str = "development"
    debug: bool = False

    mongodb_uri: str = Field(..., min_length=1)
    mongodb_db_name: str = Field(..., min_length=1)

    jwt_secret_key: str = Field(..., min_length=16)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=60, ge=5, le=1440)

    cors_origins: str = "http://localhost:3000"

    default_admin_name: str = "Admin"
    default_admin_email: str = "admin@appzeon.com"
    default_admin_password: str = Field(..., min_length=8)

    default_pm_name: str = "Project Manager"
    default_pm_email: str = "pm@appzeon.com"
    default_pm_password: str = Field(..., min_length=8)

    default_dev_name: str = "Developer"
    default_dev_email: str = "dev@appzeon.com"
    default_dev_password: str = Field(..., min_length=8)

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings loaded from environment."""
    return Settings()
