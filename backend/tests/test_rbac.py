import pytest

from app.config import Settings, parse_allowed_origins
from app.security.passwords import hash_password
from app.security.rbac import ASSIGNED_STAFF
from app.users.models import User


def test_secret_key_and_cors_origins_accept_deployment_environment_names():
    settings = Settings(
        _env_file=None,
        SECRET_KEY="SAMPLE-test-secret",
        ALLOWED_ORIGINS=" http://localhost:3000/, https://umurage.vercel.app ",
    )

    assert settings.jwt_secret == "SAMPLE-test-secret"
    assert parse_allowed_origins(settings.allowed_origins) == [
        "http://localhost:3000",
        "https://umurage.vercel.app",
    ]


def test_neon_urls_use_asyncpg_and_direct_url_for_migrations():
    settings = Settings(
        _env_file=None,
        database_url=(
            "postgresql://sample-user:sample-password@sample-pooler.example.test/"
            "sampledb?sslmode=require&channel_binding=require"
        ),
        database_url_unpooled=(
            "postgresql://sample-user:sample-password@sample.example.test/"
            "sampledb?sslmode=require&channel_binding=require"
        ),
    )

    assert settings.database_url.startswith("postgresql+asyncpg://")
    assert "ssl=require" in settings.database_url
    assert "sslmode" not in settings.database_url
    assert "channel_binding" not in settings.database_url
    assert settings.migration_database_url.startswith(
        "postgresql+asyncpg://sample-user:sample-password@sample.example.test/"
    )
    assert "ssl=require" in settings.migration_database_url
    assert "channel_binding" not in settings.migration_database_url


@pytest.mark.asyncio
async def test_unauthenticated_request_returns_401(client):
    response = await client.get("/api/auth/me")
    assert response.status_code in (401, 403)


@pytest.mark.parametrize("origin", ["http://localhost:3000", "http://127.0.0.1:3000"])
@pytest.mark.asyncio
async def test_auth_preflight_allows_frontend_origins(client, origin):
    response = await client.options(
        "/api/auth/login",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["access-control-allow-credentials"] == "true"


@pytest.mark.asyncio
async def test_assigned_staff_is_forbidden_from_admin_user_creation(client, db_session):
    user = User(
        email="sample.assigned@example.test",
        full_name="SAMPLE — Assigned Staff",
        password_hash=hash_password("SAMPLE-Only-Password-123"),
        role=ASSIGNED_STAFF,
        is_active=True,
        is_sample=True,
    )
    db_session.add(user)
    await db_session.commit()

    login = await client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "SAMPLE-Only-Password-123"},
    )
    token = login.json()["access_token"]
    response = await client.post(
        "/api/users/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "email": "sample.other@example.test",
            "full_name": "SAMPLE — Other",
            "password": "SAMPLE-Only-Password-123",
            "role": ASSIGNED_STAFF,
        },
    )
    assert response.status_code == 403
