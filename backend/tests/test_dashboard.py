import pytest
from sqlalchemy import select

from app.cases.models import CaseRecord
from app.security.passwords import hash_password
from app.users.models import User


async def create_user(db, email, role):
    user = User(
        email=email,
        full_name="SAMPLE Dashboard User",
        password_hash=hash_password("SAMPLE-Only-Password-123"),
        role=role,
        is_active=True,
        is_sample=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def auth_headers(client, email):
    response = await client.post(
        "/api/auth/login",
        json={"email": email, "password": "SAMPLE-Only-Password-123"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def draft_payload(title):
    return {
        "source": "EXTERNAL",
        "submitter_type": "INDIVIDUAL",
        "submitter_name": "SAMPLE Fictional Person",
        "email": "fictional@example.com",
        "request_type": "SAMPLE — Legal interpretation",
        "title": title,
        "description": "Fictional dashboard test record.",
        "legal_question": "How does this fictional rule apply?",
    }


@pytest.mark.asyncio
async def test_dashboard_overview_is_limited_to_cases_the_user_can_access(client, db_session):
    await create_user(db_session, "dashboard-owner@example.test", "ASSIGNED_STAFF")
    await create_user(db_session, "dashboard-outsider@example.test", "ASSIGNED_STAFF")
    owner_headers = await auth_headers(client, "dashboard-owner@example.test")
    outsider_headers = await auth_headers(client, "dashboard-outsider@example.test")

    own_draft = await client.post("/api/cases", headers=owner_headers, json=draft_payload("SAMPLE Visible dashboard case"))
    hidden_draft = await client.post("/api/cases", headers=outsider_headers, json=draft_payload("SAMPLE Hidden dashboard case"))
    assert own_draft.status_code == 201
    assert hidden_draft.status_code == 201

    response = await client.get("/api/dashboard/overview", headers=owner_headers)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["metrics"]["accessible_cases"] == 1
    assert data["metrics"]["drafts_by_me"] == 1
    assert data["status_counts"] == {"DRAFT": 1}
    assert [row["title"] for row in data["recent_cases"]] == ["SAMPLE Visible dashboard case"]
    assert data["recent_cases"][0]["registrar_name"] is None
    assert "SAMPLE Hidden dashboard case" not in response.text


@pytest.mark.asyncio
async def test_dashboard_overview_gives_admin_system_scope_without_approval_role(client, db_session):
    await create_user(db_session, "dashboard-admin@example.test", "ADMIN")
    await create_user(db_session, "dashboard-staff@example.test", "ASSIGNED_STAFF")
    headers = await auth_headers(client, "dashboard-admin@example.test")
    staff_headers = await auth_headers(client, "dashboard-staff@example.test")
    created = await client.post("/api/cases", headers=staff_headers, json={**draft_payload("SAMPLE Admin-visible draft"), "registration_step": 2})
    assert created.status_code == 201
    db_session.add(CaseRecord(
        registrar_id=(await db_session.execute(select(User).where(User.email == "dashboard-staff@example.test"))).scalar_one().id,
        source="EXTERNAL",
        request_type="SAMPLE legal request",
        title="SAMPLE submitted case visible to admin",
        description="Fictional submitted case for the admin dashboard test.",
        legal_question="How does this fictional rule apply?",
        status="REGISTERED",
        reference="UMG-SAMPLE-ADMIN-DASHBOARD-001",
    ))
    await db_session.commit()
    response = await client.get("/api/dashboard/overview", headers=headers)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["role"] == "ADMIN"
    assert data["metrics"]["accessible_cases"] == 2
    assert data["metrics"]["drafts_by_me"] == 0
    assert data["status_counts"] == {"DRAFT": 1, "REGISTERED": 1}
    assert data["metrics"]["total_users"] == 2
    assert data["workflow_counts"] == {}
    draft_row = next(row for row in data["recent_cases"] if row["status"] == "DRAFT")
    assert draft_row["title"] == "SAMPLE Admin-visible draft"
    assert draft_row["registrar_name"] == "SAMPLE Dashboard User"
    assert draft_row["registration_step"] == 2
