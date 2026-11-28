import pytest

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

    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 401
