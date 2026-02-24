import os
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None)

    openai_api_key: str = os.environ.get("OPENAI_API_KEY", "")
    openai_base_url: str | None = os.environ.get("OPENAI_BASE_URL") or None
    relay_auth_token: str = os.environ.get("RELAY_AUTH_TOKEN", "")
    openai_model: str = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")


settings = Settings()
