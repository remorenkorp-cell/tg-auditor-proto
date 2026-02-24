import os
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None)

    redis_url: str = os.environ.get("REDIS_URL", "")
    session_ttl_seconds: int = int(os.environ.get("SESSION_TTL_SECONDS", "3600"))
    session_enc_key: str = os.environ.get("SESSION_ENC_KEY", "")
    relay_base_url: str = os.environ.get("RELAY_BASE_URL", "")
    relay_auth_token: str = os.environ.get("RELAY_AUTH_TOKEN", "")
    openai_model: str = os.environ.get("OPENAI_MODEL", "")
    tg_api_id: int = int(os.environ.get("TG_API_ID", "0"))
    tg_api_hash: str = os.environ.get("TG_API_HASH", "")


settings = Settings()
