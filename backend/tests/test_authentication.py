import pytest
import jwt
from datetime import datetime, timedelta, timezone

from app.config import settings
from app.departments.models import Department
from app.security.passwords import hash_password
from app.security.rbac import ASSIGNED_STAFF
from app.users.models import User


@pytest.mark.asyncio
async def test_login_success_and_me(client, db_session):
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
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]

    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "sample.assigned@example.test"
    assert login.cookies.get("umurage_refresh")
    assert "path=/api/auth" in login.headers.get("set-cookie", "").lower()


@pytest.mark.asyncio
async def test_login_rejects_bad_password(client, db_session):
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

    response = await client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "incorrect-password"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_access_token_revocation_on_logout(client, db_session):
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

    logout = await client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout.status_code == 204
    assert "private" in logout.headers.get("cache-control", "")
    deleted_cookie = logout.headers.get("set-cookie", "")
    assert "umurage_refresh=" in deleted_cookie
    assert "path=/api/auth" in deleted_cookie.lower()
    assert "max-age=0" in deleted_cookie.lower()
    assert "samesite=strict" in deleted_cookie.lower()

    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 401
    assert "no-store" in me.headers.get("cache-control", "")


@pytest.mark.asyncio
async def test_logout_revokes_refresh_cookie_and_case_api_access(client, db_session):
    user = User(
        email="sample.assigned@example.test",
        full_name="SAMPLE Assigned Staff",
        password_hash=hash_password("SAMPLE-Only-Password-123"),
        role=ASSIGNED_STAFF,
        is_active=True,
        is_sample=True,
    )
    db_session.add(user)
    await db_session.commit()
    login = await client.post("/api/auth/login", json={"email": user.email, "password": "SAMPLE-Only-Password-123"})
    access = login.json()["access_token"]
    refresh = login.cookies.get("umurage_refresh")
    assert refresh

    before = await client.get("/api/cases", headers={"Authorization": f"Bearer {access}"})
    assert before.status_code == 200
    assert "no-store" in before.headers.get("cache-control", "")
    assert (await client.post("/api/auth/logout", headers={"Authorization": f"Bearer {access}"})).status_code == 204

    after = await client.get("/api/cases", headers={"Authorization": f"Bearer {access}"})
    client.cookies.set("umurage_refresh", refresh, domain="test", path="/api/auth")
    refresh_after_logout = await client.post("/api/auth/refresh")
    assert after.status_code == 401
    assert refresh_after_logout.status_code == 401
    assert "path=/api/auth" in refresh_after_logout.headers.get("set-cookie", "").lower()
    assert "max-age=0" in refresh_after_logout.headers.get("set-cookie", "").lower()


@pytest.mark.asyncio
async def test_refresh_rotates_cookie_and_returns_a_valid_access_token(client, db_session):
    user = User(
        email="refresh.rotation@example.test",
        full_name="SAMPLE Refresh Rotation",
        password_hash=hash_password("SAMPLE-Only-Password-123"),
        role=ASSIGNED_STAFF,
        is_active=True,
        is_sample=True,
    )
    db_session.add(user)
    await db_session.commit()
    login = await client.post("/api/auth/login", json={"email": user.email, "password": "SAMPLE-Only-Password-123"})
    old_refresh = login.cookies.get("umurage_refresh")
    assert old_refresh

    response = await client.post("/api/auth/refresh")
    assert response.status_code == 200, response.text
    assert response.json().get("access_token")
    assert response.cookies.get("umurage_refresh")
    assert response.cookies.get("umurage_refresh") != old_refresh
    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {response.json()['access_token']}"})
    assert me.status_code == 200

    client.cookies.clear()
    client.cookies.set("umurage_refresh", old_refresh, domain="test", path="/api/auth")
    replay = await client.post("/api/auth/refresh")
    assert replay.status_code == 401
    assert "max-age=0" in replay.headers.get("set-cookie", "").lower()


@pytest.mark.asyncio
async def test_expired_refresh_cookie_is_rejected_and_cleared(client, db_session):
    user = User(
        email="refresh.expired@example.test",
        full_name="SAMPLE Expired Refresh",
        password_hash=hash_password("SAMPLE-Only-Password-123"),
        role=ASSIGNED_STAFF,
        is_active=True,
        is_sample=True,
    )
    db_session.add(user)
    await db_session.commit()
    now = datetime.now(timezone.utc)
    expired = jwt.encode({
        "sub": str(user.id),
        "role": user.role,
        "token_version": user.token_version,
        "type": "refresh",
        "jti": "expired-sample-jti",
        "iat": now - timedelta(days=2),
        "exp": now - timedelta(days=1),
    }, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    client.cookies.set("umurage_refresh", expired, domain="test", path="/api/auth")

    response = await client.post("/api/auth/refresh")
    assert response.status_code == 401
    assert "max-age=0" in response.headers.get("set-cookie", "").lower()
