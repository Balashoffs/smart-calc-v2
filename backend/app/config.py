from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path

_PLACEHOLDER = "change-me-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str = "postgresql://postgres:postgres@localhost:5432/smart_calc"
    jwt_secret: str = _PLACEHOLDER
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 10080  # 7 days; override via .env
    refresh_token_expire_days: int = 7
    upload_dir: Path = Path("uploads")
    cors_origins: list[str] = ["http://localhost:5173"]

    @field_validator("jwt_secret")
    @classmethod
    def jwt_secret_must_be_changed(cls, v: str) -> str:
        if v == _PLACEHOLDER:
            raise ValueError(
                "JWT_SECRET is still set to the placeholder value "
                f'"{_PLACEHOLDER}". Set a strong secret via the JWT_SECRET '
                "environment variable before running in production."
            )
        return v


settings = Settings()
