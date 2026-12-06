from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # extra="ignore": .env also holds settings for other tools (such as
    # POSTGRES_PASSWORD for docker compose) that this class does not use.
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )
    database_url: str
    test_database_url: str | None = None
    base_url: str = "http://localhost:8000"
    api_key: SecretStr


settings = Settings()  # type: ignore[call-arg] # Loaded from .env file
