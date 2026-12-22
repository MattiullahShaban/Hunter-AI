from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]
BACKEND = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT / ".env", BACKEND / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    hunter_api_host: str = "127.0.0.1"
    hunter_api_port: int = 8000
    database_url: str = ""
    cors_origins: str = "http://localhost:3000"

    def resolved_database_url(self) -> str:
        if self.database_url.strip():
            url = self.database_url.strip()
            # Fix relative sqlite paths so they always land in backend/data
            if url.startswith("sqlite+aiosqlite:///./") or url.startswith("sqlite+aiosqlite://./"):
                (BACKEND / "data").mkdir(parents=True, exist_ok=True)
                return f"sqlite+aiosqlite:///{(BACKEND / 'data' / 'hunter.db').as_posix()}"
            return url
        (BACKEND / "data").mkdir(parents=True, exist_ok=True)
        return f"sqlite+aiosqlite:///{(BACKEND / 'data' / 'hunter.db').as_posix()}"

    # Pakistan marketplace defaults
    daraz_domain: str = "www.daraz.pk"

    aliexpress_app_key: str = ""
    aliexpress_app_secret: str = ""
    aliexpress_tracking_id: str = "default"
    aliexpress_ship_to: str = "PK"
    aliexpress_currency: str = "PKR"

    # Social — easy free keys
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "HunterAI/1.0"

    youtube_api_key: str = ""

    lookback_days: int = 30

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
