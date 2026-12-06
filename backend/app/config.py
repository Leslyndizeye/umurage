from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_asyncpg_url(url: str | None) -> str | None:
    if url is None:
        return None

    parsed = urlsplit(url)
    if parsed.scheme not in {"postgres", "postgresql", "postgresql+asyncpg"}:
        return url

    query = []
    has_ssl = any(
        key.lower() == "ssl"
        for key, _ in parse_qsl(parsed.query, keep_blank_values=True)
    )
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        if key.lower() == "channel_binding":
            continue
        if key.lower() == "sslmode":
            if has_ssl:
                continue
            key = "ssl"
        query.append((key, value))
    return urlunsplit(
        (
            "postgresql+asyncpg",
            parsed.netloc,
            parsed.path,
            urlencode(query),
            parsed.fragment,
        )
    )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(
            Path(__file__).resolve().parents[1] / ".env",
            Path(__file__).resolve().parents[2] / ".env.local",
        ),
        extra="ignore",
    )

    database_url: str = (
        "postgresql+asyncpg://umurage:umurage_dev_password"
        "@127.0.0.1:5433/umurage"
    )
    database_url_unpooled: str | None = None
    jwt_secret: str = Field(
        default="SAMPLE_CHANGE_ME_BEFORE_DEPLOYMENT",
        validation_alias=AliasChoices("SECRET_KEY", "JWT_SECRET"),
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    frontend_url: str = "http://localhost:3000"
    allowed_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        validation_alias=AliasChoices("ALLOWED_ORIGINS", "allowed_origins"),
    )
    app_env: str = "development"
    user_department_code: str = "LEGAL"
    user_department_name: str = "Legal Services and Board Affairs Department"
    case_upload_dir: Path = Path(__file__).resolve().parents[1] / "private_uploads"
    case_upload_max_bytes: int = 10 * 1024 * 1024
    legal_library_upload_dir: Path = Path(__file__).resolve().parents[1] / "private_uploads" / "legal_library"
    signature_upload_dir: Path = Path(__file__).resolve().parents[1] / "private_uploads" / "signatures"
    r2_access_key_id: str | None = None
    r2_secret_access_key: str | None = None
    r2_endpoint_url: str | None = None
    r2_bucket_name: str | None = None

    @field_validator("database_url", "database_url_unpooled", mode="before")
    @classmethod
    def use_asyncpg_for_postgres(cls, value: str | None) -> str | None:
        return normalize_asyncpg_url(value)

    @property
    def migration_database_url(self) -> str:
        return self.database_url_unpooled or self.database_url


def parse_allowed_origins(origins: str) -> list[str]:
    return [origin.strip().rstrip("/") for origin in origins.split(",") if origin.strip()]


settings = Settings()
