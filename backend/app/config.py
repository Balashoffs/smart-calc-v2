from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    database_url: str = "postgresql://postgres:postgres@localhost:5432/smart_calc"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    upload_dir: Path = Path("uploads")

    class Config:
        env_file = ".env"


settings = Settings()
settings.upload_dir.mkdir(exist_ok=True)
