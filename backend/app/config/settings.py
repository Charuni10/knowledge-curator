from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Knowledge Curator"
    app_version: str = "0.1.0"
    debug: bool = True

    # SQLite by default -- zero setup. Swap to e.g.
    # postgresql+asyncpg://user:pass@host/db for production.
    DATABASE_URL: str = "sqlite+aiosqlite:///./knowledge_curator_app.db"

    secret_key: str = "dev-secret-change-me"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30

    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]


settings = Settings()
