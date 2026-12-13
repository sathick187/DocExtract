from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):

    APP_NAME: str = "DocExtract"

    DEBUG: bool = True

    GOOGLE_API_KEY: str

    DATABASE_URL: str = "sqlite:///./docextract.db"

    PRIMARY_MODEL: str = "gemini-2.5-flash"

    FALLBACK_MODEL: str = "gemini-2.5-pro"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

settings = Settings()