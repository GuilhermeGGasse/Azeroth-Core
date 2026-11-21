
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    TEST_DATABASE_URL: str | None = None

    USE_TEST_DATABASE: bool = False

    OPENAI_API_KEY: str

    EMBEDDING_MODEL: str = "text-embedding-3-small"
    LLM_MODEL: str = "gpt-4o-mini"

    WIKI_API_URL: str = "https://warcraft.wiki.gg/api.php"

    WIKI_CONNECT_TIMEOUT: float = 10.0
    WIKI_TIMEOUT: float = 30.0
    WIKI_WRITE_TIMEOUT: float = 10.0
    WIKI_POOL_TIMEOUT: float = 10.0

    WIKI_USER_AGENT: str = "AzerothCore/1.0"

    WIKI_MAX_RETRIES: int = 3
    WIKI_RETRY_BASE_DELAY: float = 2.0
    WIKI_RETRY_MAX_DELAY: float = 30.0

    # Authentication
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Cookie and CORS configuration
    FRONTEND_ORIGINS: str = "http://localhost:3000"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"

    RESEARCH_POLL_INTERVAL: float = 5.0
    RESEARCH_PROCESSING_TIMEOUT: int = 600
    RESEARCH_MAX_ATTEMPTS: int = 3
    RESEARCH_MIN_SIMILARITY: float = 0.40

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )


settings = Settings()
