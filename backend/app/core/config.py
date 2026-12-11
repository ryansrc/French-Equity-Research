"""Application configuration loaded from environment (.env).

All settings are required unless a default is given. Secrets must come from
the environment — never hard-coded here.
"""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Application ---
    app_name: str = "french-equity-research"
    app_env: str = "development"
    app_debug: bool = True
    app_secret: str = Field(default="dev-secret-change-me", min_length=8)

    # --- PostgreSQL ---
    postgres_server: str = "fer-db"
    postgres_port: int = 5432
    postgres_user: str = "fer"
    postgres_password: str = "fer-dev-change-me"
    postgres_db: str = "fer"
    postgres_data_dir: str = "/var/lib/postgresql/data"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_server}:{self.postgres_port}/{self.postgres_db}"
        )

    # --- Services ---
    api_port: int = 8000
    frontend_port: int = 80
    worker_concurrency: int = 2

    # --- Collection ---
    collection_enabled: bool = True
    collection_interval_hours: int = 24
    user_agent: str = "FrenchEquityResearch/1.0 (personal; contact: admin@example.com)"

    # --- Directories ---
    data_dir: str = "/app/data"
    raw_dir: str = "/app/data/raw"
    reports_dir: str = "/app/data/reports"
    exports_dir: str = "/app/data/exports"
    logs_dir: str = "/app/logs"


settings = Settings()
