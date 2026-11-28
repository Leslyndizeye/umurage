import pytest

from app.security.passwords import hash_password
from app.security.rbac import ASSIGNED_STAFF
from app.users.models import User


@pytest.mark.asyncio
async def test_unauthenticated_request_returns_401(client):
    response = await client.get("/api/auth/me")
    assert response.status_code in (401, 403)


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
