import pytest
from sqlalchemy import select

from app.audit.models import AuditLog
from app.cases.models import CaseActivity, CaseRecord
from app.security.passwords import hash_password
from app.users.models import User


@pytest.mark.asyncio
async def test_global_audit_log_is_admin_only_and_includes_case_activity(client, db_session):
    admin = User(email="audit.admin@example.test", full_name="SAMPLE Audit Admin", password_hash=hash_password("SAMPLE-Only-Password-123"), role="ADMIN", is_active=True)
    staff = User(email="audit.staff@example.test", full_name="SAMPLE Legal Officer", password_hash=hash_password("SAMPLE-Only-Password-123"), role="ASSIGNED_STAFF", is_active=True)
    db_session.add_all([admin, staff])
    await db_session.flush()
    case = CaseRecord(registrar_id=staff.id, reference="UM-SAMPLE-AUDIT", source="EXTERNAL", request_type="Advice", title="SAMPLE audit case", description="Fictional test case details.", legal_question="Fictional question for audit testing.", status="DRAFT")
    case.activities = [CaseActivity(actor_id=staff.id, event_type="CASE_REGISTERED", details={"workflow_stage": "ASSIGNED_STAFF"})]
    db_session.add(case)
    await db_session.flush()
    await db_session.commit()

    denied = await client.get("/api/admin/audit-logs")
    assert denied.status_code in {401, 403}
    staff_login = await client.post("/api/auth/login", json={"email": staff.email, "password": "SAMPLE-Only-Password-123"})
    staff_headers = {"Authorization": f"Bearer {staff_login.json()['access_token']}"}
    assert (await client.get("/api/admin/audit-logs", headers=staff_headers)).status_code == 403

    admin_login = await client.post("/api/auth/login", json={"email": admin.email, "password": "SAMPLE-Only-Password-123"})
    headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    result = await client.get("/api/admin/audit-logs?q=UM-SAMPLE-AUDIT&page=1&page_size=10", headers=headers)
    assert result.status_code == 200
    payload = result.json()
    entry = next(row for row in payload["items"] if row["action_type"] == "CASE_REGISTERED")
    assert entry["actor_name"] == "SAMPLE Legal Officer"
    assert entry["entity_reference"] == "UM-SAMPLE-AUDIT"
    assert entry["details"]["workflow_stage"] == "ASSIGNED_STAFF"
    assert payload["total"] >= 1


@pytest.mark.asyncio
async def test_global_audit_rows_cannot_be_updated_or_deleted(db_session):
    actor = User(email="append.admin@example.test", full_name="SAMPLE Append Admin", password_hash="not-used", role="ADMIN", is_active=True)
    db_session.add(actor)
    await db_session.flush()
    row = AuditLog(actor_id=actor.id, actor_name=actor.full_name, action_type="TEST_EVENT", entity_type="Test", details={})
    db_session.add(row)
    await db_session.commit()
    row_id = row.id
    row.action_type = "CHANGED"
    with pytest.raises(ValueError, match="append-only"):
        await db_session.commit()
    await db_session.rollback()
    assert (await db_session.scalar(select(AuditLog.action_type).where(AuditLog.id == row_id))) == "TEST_EVENT"


@pytest.mark.asyncio
async def test_failed_login_is_audited_without_recording_password(client, db_session):
    response = await client.post("/api/auth/login", json={"email": "unknown.audit@example.test", "password": "not-a-real-password"})
    assert response.status_code == 401
    row = await db_session.scalar(select(AuditLog).where(AuditLog.action_type == "AUTH_LOGIN_FAILED"))
    assert row is not None
    assert row.actor_name == "Unverified account"
    assert row.entity_reference == "unknown.audit@example.test"
    assert "password" not in str(row.details).lower()
