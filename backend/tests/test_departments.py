import pytest

from app.security.passwords import hash_password
from app.security.rbac import ADMIN, ASSIGNED_STAFF
from app.users.models import User


async def auth_token(client, db_session, role):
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
async def test_admin_can_create_and_list_departments(client, db_session):
    token = await auth_token(client, db_session, ADMIN)
    headers = {"Authorization": f"Bearer {token}"}
    created = await client.post(
        "/api/departments/",
        headers=headers,
        json={"name": "SAMPLE — Placeholder Department", "code": "SAMPLE-PD", "is_sample": True},
    )
    assert created.status_code == 201

    listed = await client.get("/api/departments/", headers=headers)
    assert listed.status_code == 200
    placeholder = next(row for row in listed.json() if row["code"] == "SAMPLE-PD")
    assert placeholder["name"] == "SAMPLE — Placeholder Department"


@pytest.mark.asyncio
async def test_assigned_staff_cannot_access_department_admin(client, db_session):
    token = await auth_token(client, db_session, ASSIGNED_STAFF)
    response = await client.get(
        "/api/departments/",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
