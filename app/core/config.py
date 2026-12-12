from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    DATABASE_URL: str

    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    SECRET_KEY: str
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.7-flash"

    DOCUMENT_STORAGE_PATH: str = "storage/documents"
    REGULATORY_STORAGE_PATH: str = "storage/regulatory_documents"
    MAX_DOCUMENT_SIZE_MB: int = 10

    ENABLE_REGULATORY_SCHEDULER: bool = True
    ENABLE_AUTO_PIPELINE: bool = True
    MONITOR_TICK_SECONDS: int = 300

    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str | None = None
    SMTP_USE_TLS: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()
