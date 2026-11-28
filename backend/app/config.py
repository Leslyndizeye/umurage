from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = (
        "postgresql+asyncpg://umurage:umurage_dev_password"
        "@localhost:5432/umurage"
    )
    jwt_secret: str = "SAMPLE_CHANGE_ME_BEFORE_DEPLOYMENT"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    app_env: str = "development"


settings = Settings()
