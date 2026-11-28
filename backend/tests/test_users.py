import pytest

from app.security.passwords import hash_password
from app.security.rbac import ASSIGNED_STAFF, COMMISSIONER
from app.users.models import User


async def login(client, db_session, role):
    user = User(
        email=f"{role.lower()}@example.test",
        full_name=f"SAMPLE — {role}",
        password_hash=hash_password("SAMPLE-Only-Password-123"),
        role=role,
        is_active=True,
        is_sample=True,
    )
    db_session.add(user)
    await db_session.commit()
    response = await client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "SAMPLE-Only-Password-123"},
    )
    return response.json()["access_token"]


@pytest.mark.asyncio
async def test_admin_can_create_user(client, db_session):
    token = await login(client, db_session, COMMISSIONER)
    response = await client.post(
        "/api/users/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "email": "sample.staff@example.test",
            "full_name": "SAMPLE — Staff",
            "password": "SAMPLE-Only-Password-123",
            "role": ASSIGNED_STAFF,
            "is_sample": True,
        },
    )
    assert response.status_code == 201
    assert response.json()["email"] == "sample.staff@example.test"


@pytest.mark.asyncio
async def test_assigned_staff_cannot_create_user(client, db_session):
    token = await login(client, db_session, ASSIGNED_STAFF)
    response = await client.post(
        "/api/users/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "email": "sample.other@example.test",
            "full_name": "SAMPLE — Other",
            "password": "SAMPLE-Only-Password-123",
            "role": ASSIGNED_STAFF,
            "is_sample": True,
        },
    )
    assert response.status_code == 403
