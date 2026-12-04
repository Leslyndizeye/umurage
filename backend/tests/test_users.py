import pytest

from sqlalchemy import select

from app.departments.models import Department
from app.security.passwords import hash_password
from urllib.parse import parse_qs, urlparse

from app.security.rbac import ADMIN, ASSIGNED_STAFF, COMMISSIONER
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
async def test_admin_can_invite_user_and_user_sets_own_password(client, db_session):
    token = await login(client, db_session, ADMIN)
    legal_department = await db_session.scalar(select(Department).where(Department.code == "LEGAL"))
    response = await client.post(
        "/api/users/",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "email": "sample.staff@example.test",
            "full_name": "SAMPLE — Staff",
            "role": ASSIGNED_STAFF,
            "department_id": str(legal_department.id),
        },
    )
    assert response.status_code == 201
    assert response.json()["email"] == "sample.staff@example.test"
    assert response.json()["department_id"] == str(legal_department.id)
    assert response.json()["is_active"] is False
    assert response.json()["invitation_pending"] is True
    setup_token = parse_qs(urlparse(response.json()["invitation_url"]).query)["token"][0]

    accepted = await client.post(
        "/api/users/accept-invitation",
        json={"token": setup_token, "password": "SAMPLE-Only-Password-123"},
    )
    assert accepted.status_code == 200
    assert accepted.json()["is_active"] is True
    login_response = await client.post(
        "/api/auth/login",
        json={"email": "sample.staff@example.test", "password": "SAMPLE-Only-Password-123"},
    )
    assert login_response.status_code == 200


@pytest.mark.asyncio
async def test_user_accounts_must_be_assigned_to_the_legal_department(client, db_session):
    token = await login(client, db_session, ADMIN)
    legal_department = await db_session.scalar(select(Department).where(Department.code == "LEGAL"))
    customs_department = await db_session.scalar(select(Department).where(Department.code == "CSD"))
    base = {
        "email": "sample.staff@example.test",
        "full_name": "SAMPLE — Staff",
        "role": ASSIGNED_STAFF,
    }

    missing_department = await client.post(
        "/api/users/",
        headers={"Authorization": f"Bearer {token}"},
        json=base,
    )
    wrong_department = await client.post(
        "/api/users/",
        headers={"Authorization": f"Bearer {token}"},
        json={**base, "department_id": str(customs_department.id)},
    )
    valid_department = await client.post(
        "/api/users/",
        headers={"Authorization": f"Bearer {token}"},
        json={**base, "email": "sample.staff2@example.test", "department_id": str(legal_department.id)},
    )

    assert missing_department.status_code == 422
    assert wrong_department.status_code == 422
    assert valid_department.status_code == 201


@pytest.mark.asyncio
async def test_admin_cannot_reassign_existing_user_outside_legal_department(client, db_session):
    token = await login(client, db_session, ADMIN)
    legal_department = await db_session.scalar(select(Department).where(Department.code == "LEGAL"))
    customs_department = await db_session.scalar(select(Department).where(Department.code == "CSD"))
    user = User(
        email="sample.current-user@example.test",
        full_name="SAMPLE Current User",
        password_hash=hash_password("SAMPLE-Only-Password-123"),
        role=ASSIGNED_STAFF,
        department_id=legal_department.id,
        is_active=True,
        is_sample=True,
    )
    db_session.add(user)
    await db_session.commit()

    rejected = await client.patch(
        f"/api/users/{user.id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"department_id": str(customs_department.id)},
    )
    accepted = await client.patch(
        f"/api/users/{user.id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"department_id": str(legal_department.id)},
    )

    assert rejected.status_code == 422
    assert accepted.status_code == 200
    assert accepted.json()["department_id"] == str(legal_department.id)


@pytest.mark.asyncio
async def test_commissioner_cannot_manage_users(client, db_session):
    token = await login(client, db_session, COMMISSIONER)
    response = await client.get("/api/users/", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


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
