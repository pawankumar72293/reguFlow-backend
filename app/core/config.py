from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    DATABASE_URL: str

    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    SECRET_KEY: str
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.7-flash"
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

settings = Settings()

DOCUMENT_STORAGE_PATH: str = "storage/documents"
MAX_DOCUMENT_SIZE_MB: int = 10