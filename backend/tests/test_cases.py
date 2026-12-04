import pytest
from types import SimpleNamespace
from sqlalchemy import select

from app.audit.models import AuditLog
from app.cases.models import CaseActivity, CaseAttachment, CaseParty, CaseRecord, CaseRelatedLink, CaseReview, LegalOpinionVersion
from app.cases.router import _related_score, _text_similarity
from app.cases.schemas import RelatedCaseQuery
from app.security.passwords import hash_password
from app.users.models import User


def test_related_case_score_uses_the_documented_numeric_weights():
    query = RelatedCaseQuery(legal_work_category_code="ADVICE", request_type_code="FORMAL_OPINION")
    candidate = SimpleNamespace(
        legal_question="", additional_legal_questions=[], description="", title="", background_facts="",
        legal_sources=[], tax_type_codes=[], tax_topic="", tax_periods=[], previous_actions="",
        legal_work_category_code="ADVICE", request_type_code="FORMAL_OPINION",
    )

    score, reasons = _related_score(query, candidate)

    # Category and request type each match (0.5 + 0.5), contributing C=1.0 * 0.05.
    assert score == 5.0
    assert reasons == ["Case category and assistance"]
    assert _text_similarity("customs customs customs", "customs") == 1.0


async def make_user(db, email, role):
    user = User(email=email, full_name=email.split("@")[0], password_hash=hash_password("SAMPLE-Only-Password-123"), role=role, is_active=True, is_sample=True)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def token_for(client, email):
    response = await client.post("/api/auth/login", json={"email": email, "password": "SAMPLE-Only-Password-123"})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def external_case(title="SAMPLE legal request"):
    return {
        "source": "EXTERNAL", "submitter_type": "INDIVIDUAL", "submitter_name": "SAMPLE Person",
        "email": "person@example.com", "legal_work_category_code": "LEGAL_ADVICE", "request_type_code": "LEGAL_ADVICE_FORMAL_LEGAL_OPINION", "request_type": "Formal Legal Opinion", "title": title,
        "received_date": "2026-12-01", "received_channel": "EMAIL",
        "description": "SAMPLE request for legal guidance on a fictional matter.",
        "legal_question": "SAMPLE question about the application of a fictional rule?",
    }


@pytest.mark.asyncio
async def test_draft_can_be_saved_then_submitted_with_unique_server_references(client, db_session):
    registrar = await make_user(db_session, "registrar@example.test", "ASSIGNED_STAFF")
    officer = await make_user(db_session, "selected-officer@example.test", "ASSIGNED_STAFF")
    supervisor = await make_user(db_session, "selected-supervisor@example.test", "SUPERVISOR")
    headers = await token_for(client, "registrar@example.test")
    assignment = {"assigned_officer_id": str(officer.id), "supervisor_id": str(supervisor.id)}
    draft_response = await client.post("/api/cases", headers=headers, json={"source": "EXTERNAL", **assignment})
    assert draft_response.status_code == 201, draft_response.text
    draft = draft_response.json()
    assert draft["status"] == "DRAFT"
    assert draft["reference"] is None

    data = external_case()
    missing_version = await client.patch(f"/api/cases/{draft['id']}", headers=headers, json=data)
    assert missing_version.status_code == 428
    updated = await client.patch(
        f"/api/cases/{draft['id']}",
        headers=headers,
        json={**data, **assignment, "expected_version": draft["version"]},
    )
    assert updated.status_code == 200, updated.text
    submitted = await client.post(f"/api/cases/{draft['id']}/submit", headers=headers)
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["status"] == "ASSIGNED"
    assert submitted.json()["workflow_stage"] == "ASSIGNED_STAFF"
    assert submitted.json()["reference"].startswith("UM-")
    assert submitted.json()["assigned_officer_id"] == str(officer.id)
    assert submitted.json()["supervisor_id"] == str(supervisor.id)
    assert submitted.json()["registrar_id"] == str(registrar.id)
    assert submitted.json()["registrar_id"] not in {submitted.json()["assigned_officer_id"], submitted.json()["supervisor_id"]}
    assert submitted.json()["activities"][-1]["event_type"] == "CASE_REGISTERED"
    assert submitted.json()["activities"][-1]["details"]["assigned_officer_name"] == officer.full_name
    second = await client.post("/api/cases", headers=headers, json={**data, **assignment, "title": "SAMPLE second matter"})
    second_submission = await client.post(f"/api/cases/{second.json()['id']}/submit", headers=headers)
    assert second_submission.status_code == 200
    assert second_submission.json()["reference"] != submitted.json()["reference"]


@pytest.mark.asyncio
async def test_case_list_filters_are_scoped_and_include_assigned_officer_name(client, db_session):
    registrar = await make_user(db_session, "list-registrar@example.test", "ASSIGNED_STAFF")
    officer = await make_user(db_session, "list-officer@example.test", "ASSIGNED_STAFF")
    supervisor = await make_user(db_session, "list-supervisor@example.test", "SUPERVISOR")
    other_officer = await make_user(db_session, "list-other-officer@example.test", "ASSIGNED_STAFF")
    registrar_headers = await token_for(client, registrar.email)
    officer_headers = await token_for(client, officer.email)
    other_headers = await token_for(client, other_officer.email)

    draft = await client.post("/api/cases", headers=registrar_headers, json=external_case("Scoped list case"))
    assignment = {"assigned_officer_id": str(officer.id), "supervisor_id": str(supervisor.id)}
    updated = await client.patch(
        f"/api/cases/{draft.json()['id']}", headers=registrar_headers,
        json={**external_case("Scoped list case"), **assignment, "expected_version": draft.json()["version"]},
    )
    assert updated.status_code == 200, updated.text
    submitted = await client.post(f"/api/cases/{draft.json()['id']}/submit", headers=registrar_headers)
    assert submitted.status_code == 200, submitted.text

    listed = await client.get("/api/cases?status=ASSIGNED&scope=assigned", headers=officer_headers)
    assert listed.status_code == 200, listed.text
    assert len(listed.json()) == 1
    item = listed.json()[0]
    assert item["status"] == "ASSIGNED"
    assert item["reference"] == submitted.json()["reference"]
    assert item["assigned_officer_name"] == officer.full_name
    assert (await client.get("/api/cases?scope=assigned", headers=other_headers)).json() == []

    unfinished = await client.post("/api/cases", headers=registrar_headers, json=external_case("Still a draft"))
    drafts = await client.get("/api/cases?status=DRAFT", headers=registrar_headers)
    assert drafts.status_code == 200, drafts.text
    assert any(item["id"] == unfinished.json()["id"] and item["status"] == "DRAFT" for item in drafts.json())


@pytest.mark.asyncio
async def test_case_list_accepts_reserved_sample_email_domain(client, db_session):
    registrar = await make_user(db_session, "reserved-email-registrar@example.test", "ASSIGNED_STAFF")
    headers = await token_for(client, registrar.email)
    case = CaseRecord(
        source="EXTERNAL",
        request_type="SAMPLE - Request for Legal Opinion",
        title="SAMPLE - Reserved email domain case",
        description="SAMPLE - Fictional case for response serialization.",
        legal_question="SAMPLE - Fictional legal question?",
        email="sample.contact@example.test",
        registrar_id=registrar.id,
    )
    db_session.add(case)
    await db_session.commit()
    db_session.add(
        CaseParty(
            case_id=case.id,
            role="REQUESTING_PARTY",
            name="SAMPLE Contact",
            party_type="INDIVIDUAL",
            contact_email="sample.contact@example.test",
        )
    )
    await db_session.commit()

    response = await client.get(
        "/api/cases?source=EXTERNAL&state=DRAFT",
        headers=headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()[0]["email"] == "sample.contact@example.test"
    assert response.json()[0]["affected_parties"][0]["contact_email"] == "sample.contact@example.test"


@pytest.mark.asyncio
async def test_registration_requires_both_assignments_without_registering_partial_case(client, db_session):
    await make_user(db_session, "required-assignment@example.test", "ASSIGNED_STAFF")
    headers = await token_for(client, "required-assignment@example.test")
    draft = await client.post("/api/cases", headers=headers, json=external_case())
    assert draft.status_code == 201, draft.text
    response = await client.post(f"/api/cases/{draft.json()['id']}/submit", headers=headers)
    assert response.status_code == 422
    latest = await client.get(f"/api/cases/{draft.json()['id']}", headers=headers)
    assert latest.json()["status"] == "DRAFT"
    assert latest.json()["reference"] is None
    assert latest.json()["assigned_officer_id"] is None
    assert latest.json()["supervisor_id"] is None


@pytest.mark.asyncio
async def test_draft_persists_registration_step_and_updates_same_record(client, db_session):
    await make_user(db_session, "step-draft@example.test", "ASSIGNED_STAFF")
    headers = await token_for(client, "step-draft@example.test")
    created = await client.post("/api/cases", headers=headers, json={**external_case(), "registration_step": 2})
    assert created.status_code == 201, created.text
    case_id = created.json()["id"]
    assert created.json()["registration_step"] == 2
    updated = await client.patch(f"/api/cases/{case_id}", headers=headers, json={**external_case(), "registration_step": 4, "expected_version": created.json()["version"]})
    assert updated.status_code == 200, updated.text
    assert updated.json()["id"] == case_id
    assert updated.json()["registration_step"] == 4
    assert updated.json()["version"] > created.json()["version"]
    stale = await client.patch(f"/api/cases/{case_id}", headers=headers, json={**external_case("SAMPLE stale overwrite"), "expected_version": created.json()["version"]})
    assert stale.status_code == 409
    assert "changed in another session" in stale.json()["detail"]


@pytest.mark.asyncio
async def test_case_contact_validation_messages_match_inline_form(client, db_session):
    await make_user(db_session, "contact-validation@example.test", "ASSIGNED_STAFF")
    headers = await token_for(client, "contact-validation@example.test")

    invalid_email = await client.post("/api/cases", headers=headers, json={**external_case(), "email": "not-an-email"})
    assert invalid_email.status_code == 422
    assert "Enter a valid email address." in str(invalid_email.json())

    invalid_phone = await client.post("/api/cases", headers=headers, json={**external_case(), "telephone": "123"})
    assert invalid_phone.status_code == 422
    assert "Enter a valid telephone number." in str(invalid_phone.json())

    invalid_party = await client.post("/api/cases", headers=headers, json={
        **external_case(),
        "affected_parties": [{"role": "TAXPAYER", "name": "SAMPLE Person", "party_type": "INDIVIDUAL", "contact_email": "not-an-email"}],
    })
    assert invalid_party.status_code == 422
    assert "Enter a valid email address." in str(invalid_party.json())

    invalid_officer = await client.post("/api/cases", headers=headers, json={
        **external_case(), "source": "INTERNAL", "requesting_department_id": "00000000-0000-0000-0000-000000000010",
        "requesting_officer": "SAMPLE Officer", "officer_contact": "not a contact",
    })
    assert invalid_officer.status_code == 422
    assert "Enter a valid official email address or telephone number." in str(invalid_officer.json())


@pytest.mark.asyncio
async def test_internal_source_is_distinct_and_source_fields_are_validated(client, db_session):
    from app.departments.models import Department

    department = Department(name="SAMPLE Internal Department", code="SAMPLE-INT", is_active=True, is_sample=True)
    db_session.add(department)
    await db_session.commit()
    await make_user(db_session, "internal@example.test", "ASSIGNED_STAFF")
    headers = await token_for(client, "internal@example.test")
    invalid = await client.post("/api/cases", headers=headers, json={**external_case(), "source": "INTERNAL", "requesting_officer": "SAMPLE Officer"})
    assert invalid.status_code == 422
    body = {"source": "INTERNAL", "requesting_department_id": str(department.id), "requesting_officer": "SAMPLE Officer", "legal_work_category_code": "LEGAL_ADVICE", "request_type_code": "LEGAL_ADVICE_FORMAL_LEGAL_OPINION", "request_type": "Formal Legal Opinion", "title": "SAMPLE internal request", "description": "A fictional internal request for a legal review.", "legal_question": "How does a fictional rule apply?"}
    response = await client.post("/api/cases", headers=headers, json=body)
    assert response.status_code == 201, response.text
    assert response.json()["source"] == "INTERNAL"
    assert response.json()["submitter_name"] is None


@pytest.mark.asyncio
async def test_case_detail_and_secure_document_require_participation(client, db_session, monkeypatch, tmp_path):
    from app.config import settings

    await make_user(db_session, "owner@example.test", "ASSIGNED_STAFF")
    await make_user(db_session, "outsider@example.test", "ASSIGNED_STAFF")
    owner = await token_for(client, "owner@example.test")
    outsider = await token_for(client, "outsider@example.test")
    monkeypatch.setattr(settings, "case_upload_dir", tmp_path)
    draft = await client.post("/api/cases", headers=owner, json=external_case())
    assert draft.status_code == 201, draft.text
    case_id = draft.json()["id"]
    upload = await client.post(f"/api/cases/{case_id}/documents", headers=owner, files={"file": ("sample.txt", b"SAMPLE confidential document", "text/plain")}, data={"description": "Fictional document"})
    assert upload.status_code == 201, upload.text
    doc = upload.json()["attachments"][0]
    assert (await client.get(f"/api/cases/{case_id}/documents/{doc['id']}", headers=owner)).status_code == 200
    assert (await client.get(f"/api/cases/{case_id}", headers=outsider)).status_code == 404
    assert (await client.get(f"/api/cases/{case_id}/documents/{doc['id']}", headers=outsider)).status_code == 404
    assert (await client.delete(f"/api/cases/{case_id}/documents/{doc['id']}", headers=outsider)).status_code == 404
    assert (await client.delete(f"/api/cases/{case_id}/documents/{doc['id']}", headers=owner)).status_code == 204


@pytest.mark.asyncio
async def test_admin_permanent_delete_cascades_and_preserves_audit(client, db_session, monkeypatch, tmp_path):
    from app.config import settings

    admin = await make_user(db_session, "delete-admin@example.test", "ADMIN")
    registrar = await make_user(db_session, "delete-registrar@example.test", "ASSIGNED_STAFF")
    monkeypatch.setattr(settings, "case_upload_dir", tmp_path)

    case = CaseRecord(
        reference="UMG-SAMPLE-DELETE-001",
        source="EXTERNAL",
        request_type="SAMPLE request",
        title="SAMPLE case to delete",
        description="Fictional case record used in an API test.",
        legal_question="How does the fictional rule apply?",
        status="COMPLETED",
        registrar_id=registrar.id,
    )
    db_session.add(case)
    await db_session.flush()
    continuation = CaseRecord(
        reference="UMG-SAMPLE-DELETE-002",
        source="EXTERNAL",
        request_type="SAMPLE request",
        title="SAMPLE continuation case",
        description="Fictional continuation record.",
        legal_question="How does the fictional rule apply?",
        status="REGISTERED",
        registrar_id=registrar.id,
        continuation_of_case_id=case.id,
    )
    opinion = LegalOpinionVersion(
        case_id=case.id,
        version_number=1,
        body="SAMPLE draft opinion",
        created_by_id=registrar.id,
    )
    db_session.add_all([continuation, opinion])
    await db_session.flush()
    attachment_key = "a" * 32
    attachment = CaseAttachment(
        case_id=case.id,
        original_filename="sample-evidence.txt",
        storage_key=attachment_key,
        content_type="text/plain",
        size_bytes=12,
        uploaded_by_id=registrar.id,
    )
    review = CaseReview(
        case_id=case.id,
        stage="COMMISSIONER_GENERAL",
        action="SIGN",
        actor_id=admin.id,
        opinion_version_id=opinion.id,
    )
    activity = CaseActivity(
        case_id=case.id,
        actor_id=registrar.id,
        event_type="CASE_REGISTERED",
        details={},
    )
    related_link = CaseRelatedLink(
        case_id=continuation.id,
        related_case_id=case.id,
        added_by_id=registrar.id,
    )
    db_session.add_all([attachment, review, activity, related_link])
    await db_session.commit()
    admin_id = admin.id
    case_id = case.id
    case_reference = case.reference
    continuation_id = continuation.id
    attachment_id = attachment.id
    opinion_id = opinion.id
    review_id = review.id
    activity_id = activity.id
    related_link_id = related_link.id
    stored_file = tmp_path / attachment_key
    stored_file.write_text("SAMPLE file content", encoding="utf-8")

    response = await client.delete(
        f"/api/admin/cases/{case_id}",
        headers=await token_for(client, admin.email),
    )

    assert response.status_code == 204, response.text
    db_session.expire_all()
    assert await db_session.get(CaseRecord, case_id) is None
    assert await db_session.get(CaseAttachment, attachment_id) is None
    assert await db_session.get(LegalOpinionVersion, opinion_id) is None
    assert await db_session.get(CaseReview, review_id) is None
    assert await db_session.get(CaseActivity, activity_id) is None
    assert await db_session.get(CaseRelatedLink, related_link_id) is None
    retained_continuation = await db_session.get(CaseRecord, continuation_id)
    assert retained_continuation is not None
    assert retained_continuation.continuation_of_case_id is None
    assert not stored_file.exists()

    deletion_audit = await db_session.scalar(
        select(AuditLog).where(
            AuditLog.action_type == "CASE_DELETED_BY_ADMIN",
            AuditLog.entity_id == str(case_id),
        )
    )
    assert deletion_audit is not None
    assert deletion_audit.actor_id == admin_id
    assert deletion_audit.entity_reference == case_reference
    assert deletion_audit.details["case_reference"] == case_reference
    assert deletion_audit.details["continuation_links_cleared"] == 1
    preserved_history = await db_session.scalar(
        select(AuditLog).where(
            AuditLog.action_type == "CASE_REGISTERED",
            AuditLog.entity_id == str(case_id),
        )
    )
    assert preserved_history is not None


@pytest.mark.asyncio
async def test_permanent_case_delete_is_admin_only_and_returns_404_for_missing_case(client, db_session):
    staff = await make_user(db_session, "delete-non-admin@example.test", "ASSIGNED_STAFF")
    admin = await make_user(db_session, "delete-missing-admin@example.test", "ADMIN")
    case = CaseRecord(
        reference="UMG-SAMPLE-DELETE-003",
        source="EXTERNAL",
        request_type="SAMPLE request",
        title="SAMPLE protected case",
        description="Fictional case record used in an authorization test.",
        legal_question="How does the fictional rule apply?",
        status="REGISTERED",
        registrar_id=staff.id,
    )
    db_session.add(case)
    await db_session.commit()

    denied = await client.delete(
        f"/api/admin/cases/{case.id}",
        headers=await token_for(client, staff.email),
    )
    missing = await client.delete(
        "/api/admin/cases/00000000-0000-0000-0000-000000000099",
        headers=await token_for(client, admin.email),
    )

    assert denied.status_code == 403
    assert missing.status_code == 404
    assert await db_session.get(CaseRecord, case.id) is not None


@pytest.mark.asyncio
async def test_bulk_documents_and_links_are_private_to_admin_and_case_participants(client, db_session, monkeypatch, tmp_path):
    from app.config import settings

    owner = await make_user(db_session, "bulk-owner@example.test", "ASSIGNED_STAFF")
    officer = await make_user(db_session, "bulk-officer@example.test", "ASSIGNED_STAFF")
    supervisor = await make_user(db_session, "bulk-supervisor@example.test", "SUPERVISOR")
    await make_user(db_session, "bulk-admin@example.test", "ADMIN")
    await make_user(db_session, "bulk-outsider@example.test", "ASSIGNED_STAFF")
    owner_headers = await token_for(client, owner.email)
    officer_headers = await token_for(client, officer.email)
    supervisor_headers = await token_for(client, supervisor.email)
    admin_headers = await token_for(client, "bulk-admin@example.test")
    outsider_headers = await token_for(client, "bulk-outsider@example.test")
    monkeypatch.setattr(settings, "case_upload_dir", tmp_path)
    draft = await client.post("/api/cases", headers=owner_headers, json=external_case())
    case_id = draft.json()["id"]

    rejected_batch = await client.post(
        f"/api/cases/{case_id}/documents/bulk", headers=owner_headers,
        files=[("files", ("first.txt", b"First fictional document", "text/plain")), ("files", ("spoof.pdf", b"not a PDF", "application/pdf"))],
    )
    assert rejected_batch.status_code == 415
    assert (await client.get(f"/api/cases/{case_id}", headers=owner_headers)).json()["attachments"] == []
    assert list(tmp_path.iterdir()) == []

    uploaded = await client.post(
        f"/api/cases/{case_id}/documents/bulk", headers=owner_headers,
        files=[("files", ("first.txt", b"First fictional document", "text/plain")), ("files", ("second.txt", b"Second fictional document", "text/plain"))],
        data={"description": "Supporting sample material", "document_category": "EVIDENCE"},
    )
    assert uploaded.status_code == 201, uploaded.text
    assert {item["original_filename"] for item in uploaded.json()["attachments"]} == {"first.txt", "second.txt"}
    assert all(item["extraction_status"] == "COMPLETED" for item in uploaded.json()["attachments"])
    assert uploaded.json()["activities"][-1]["event_type"] == "DOCUMENTS_UPLOADED"

    from app.cases.document_extraction import ExtractionResult
    import app.cases.router as case_router
    monkeypatch.setattr(case_router, "extract_document", lambda *_: ExtractionResult("COMPLETED", "SAMPLE extracted searchable text", "plain_text", None))
    retried_id = uploaded.json()["attachments"][0]["id"]
    retried = await client.post(f"/api/cases/{case_id}/documents/{retried_id}/extract", headers=owner_headers)
    assert retried.status_code == 200, retried.text
    assert retried.json()["extraction_status"] == "COMPLETED"
    assert "extracted_text" not in retried.json()
    downloaded = await client.get(f"/api/cases/{case_id}/documents/{retried_id}", headers=owner_headers)
    assert downloaded.content == b"First fictional document"

    invalid_link = await client.post(f"/api/cases/{case_id}/document-links", headers=owner_headers, json={"title": "Unsafe", "url": "javascript:alert(1)"})
    assert invalid_link.status_code == 422
    linked = await client.post(f"/api/cases/{case_id}/document-links", headers=owner_headers, json={"url": "https://example.test/law"})
    assert linked.status_code == 201, linked.text
    link = linked.json()["document_links"][0]
    assert link["title"] == "example.test"
    updated_link = await client.patch(f"/api/cases/{case_id}/document-links/{link['id']}", headers=owner_headers, json={"url": "https://laws.example.test/updated"})
    assert updated_link.status_code == 200, updated_link.text
    assert updated_link.json()["document_links"][0]["title"] == "laws.example.test"

    assigned = await client.patch(f"/api/cases/{case_id}", headers=owner_headers, json={**external_case(), "assigned_officer_id": str(officer.id), "supervisor_id": str(supervisor.id), "expected_version": linked.json()["version"]})
    assert assigned.status_code == 200, assigned.text
    submitted = await client.post(f"/api/cases/{case_id}/submit", headers=owner_headers)
    assert submitted.status_code == 200, submitted.text

    for headers in (officer_headers, supervisor_headers, admin_headers):
        details = await client.get(f"/api/cases/{case_id}", headers=headers)
        assert details.status_code == 200
        assert len(details.json()["attachments"]) == 2
        assert details.json()["document_links"][0]["id"] == link["id"]
    admin_added_link = await client.post(f"/api/cases/{case_id}/document-links", headers=admin_headers, json={"title": "ADMIN reference", "url": "https://example.test/admin-reference"})
    assert admin_added_link.status_code == 201, admin_added_link.text
    officer_added_link = await client.post(f"/api/cases/{case_id}/document-links", headers=officer_headers, json={"title": "Officer reference", "url": "https://example.test/officer-reference"})
    assert officer_added_link.status_code == 201, officer_added_link.text
    assert (await client.post(f"/api/cases/{case_id}/document-links", headers=outsider_headers, json={"title": "Unauthorized", "url": "https://example.test/unauthorized"})).status_code == 404
    assert (await client.get(f"/api/cases/{case_id}", headers=outsider_headers)).status_code == 404
    assert (await client.post(f"/api/cases/{case_id}/documents/{retried_id}/extract", headers=outsider_headers)).status_code == 404
    for document in submitted.json()["attachments"]:
        assert (await client.get(f"/api/cases/{case_id}/documents/{document['id']}", headers=admin_headers)).status_code == 200
        assert (await client.get(f"/api/cases/{case_id}/documents/{document['id']}", headers=officer_headers)).status_code == 200
        assert (await client.get(f"/api/cases/{case_id}/documents/{document['id']}", headers=outsider_headers)).status_code == 404


@pytest.mark.asyncio
async def test_assignment_checks_employee_roles_and_lifecycle(client, db_session):
    registrar = await make_user(db_session, "case-registrar@example.test", "ASSIGNED_STAFF")
    await make_user(db_session, "supervisor@example.test", "SUPERVISOR")
    officer = await make_user(db_session, "officer@example.test", "ASSIGNED_STAFF")
    another_supervisor = await make_user(db_session, "supervisor2@example.test", "SUPERVISOR")
    await make_user(db_session, "notstaff@example.test", "DIRECTOR")
    headers = await token_for(client, "case-registrar@example.test")
    reviewer_headers = await token_for(client, "supervisor@example.test")
    draft = await client.post("/api/cases", headers=headers, json=external_case())
    case_id = draft.json()["id"]
    saved_assignment = await client.patch(f"/api/cases/{case_id}", headers=headers, json={**external_case(), "assigned_officer_id": str(officer.id), "supervisor_id": str(another_supervisor.id), "expected_version": draft.json()["version"]})
    assert saved_assignment.status_code == 200, saved_assignment.text
    await client.post(f"/api/cases/{case_id}/submit", headers=headers)
    invalid = await client.post(f"/api/cases/{case_id}/assignment", headers=reviewer_headers, json={"assigned_officer_id": str(another_supervisor.id), "supervisor_id": str(officer.id)})
    assert invalid.status_code == 422
    assigned = await client.post(f"/api/cases/{case_id}/assignment", headers=reviewer_headers, json={"assigned_officer_id": str(officer.id), "supervisor_id": str(another_supervisor.id)})
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["status"] == "ASSIGNED"


@pytest.mark.asyncio
async def test_application_admin_can_list_cases_but_cannot_register_or_approve(client, db_session):
    await make_user(db_session, "admin@example.test", "ADMIN")
    staff = await make_user(db_session, "admin-list-staff@example.test", "ASSIGNED_STAFF")
    headers = await token_for(client, "admin@example.test")
    staff_headers = await token_for(client, "admin-list-staff@example.test")
    draft = await client.post(f"/api/cases", headers=staff_headers, json={**external_case("SAMPLE admin-visible draft"), "registration_step": 3})
    assert draft.status_code == 201
    registered = CaseRecord(
        registrar_id=staff.id,
        source="EXTERNAL",
        request_type="SAMPLE legal request",
        title="SAMPLE registered case visible to admin",
        description="Fictional registered case for admin list test.",
        legal_question="How does this fictional rule apply?",
        status="REGISTERED",
        reference="UMG-SAMPLE-ADMIN-001",
    )
    db_session.add(registered)
    await db_session.commit()
    listed = await client.get("/api/cases", headers=headers)
    assert listed.status_code == 200
    cases = {item["title"]: item for item in listed.json()}
    assert set(cases) == {"SAMPLE admin-visible draft", "SAMPLE registered case visible to admin"}
    assert cases["SAMPLE admin-visible draft"]["registrar_name"] == "admin-list-staff"
    assert cases["SAMPLE admin-visible draft"]["registration_step"] == 3
    details = await client.get(f"/api/cases/{draft.json()['id']}", headers=headers)
    assert details.status_code == 200
    assert details.json()["registration_step"] == 3
    assert (await client.post("/api/cases", headers=headers, json=external_case())).status_code == 403


@pytest.mark.asyncio
async def test_case_registrar_without_assignment_role_cannot_assign(client, db_session):
    await make_user(db_session, "registrar-staff@example.test", "ASSIGNED_STAFF")
    officer = await make_user(db_session, "officer2@example.test", "ASSIGNED_STAFF")
    supervisor = await make_user(db_session, "supervisor3@example.test", "SUPERVISOR")
    headers = await token_for(client, "registrar-staff@example.test")
    draft = await client.post("/api/cases", headers=headers, json=external_case())
    case_id = draft.json()["id"]
    draft_record = draft.json()
    valid_selection = await client.patch(f"/api/cases/{case_id}", headers=headers, json={**external_case(), "assigned_officer_id": str(officer.id), "supervisor_id": str(supervisor.id), "expected_version": draft_record["version"]})
    assert valid_selection.status_code == 200
    assert (await client.get("/api/cases/assignees", headers=headers)).status_code == 200
    cannot_register_unassigned = await client.post(f"/api/cases/{case_id}/submit", headers=headers)
    assert cannot_register_unassigned.status_code == 200

    response = await client.post(f"/api/cases/{case_id}/assignment", headers=headers, json={
        "assigned_officer_id": str(officer.id), "supervisor_id": str(supervisor.id),
    })
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_case_opinion_moves_through_five_stages_and_returns_to_same_officer(client, db_session, tmp_path, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "signature_upload_dir", tmp_path / "signatures")
    registrar = await make_user(db_session, "flow-registrar@example.test", "ASSIGNED_STAFF")
    officer = await make_user(db_session, "flow-officer@example.test", "ASSIGNED_STAFF")
    supervisor = await make_user(db_session, "flow-supervisor@example.test", "SUPERVISOR")
    director = await make_user(db_session, "flow-director@example.test", "DIRECTOR")
    commissioner = await make_user(db_session, "flow-commissioner@example.test", "COMMISSIONER")
    commissioner_general = await make_user(db_session, "flow-cg@example.test", "COMMISSIONER_GENERAL")
    officer_headers = await token_for(client, officer.email)
    stage_headers = {
        role: await token_for(client, email)
        for role, email in (
            ("SUPERVISOR", supervisor.email),
            ("DIRECTOR", director.email),
            ("COMMISSIONER", commissioner.email),
            ("COMMISSIONER_GENERAL", commissioner_general.email),
        )
    }
    registrar_headers = await token_for(client, registrar.email)
    registration = await client.post("/api/cases", headers=registrar_headers, json={
        **external_case(), "assigned_officer_id": str(officer.id), "supervisor_id": str(supervisor.id),
    })
    assert registration.status_code == 201, registration.text
    case_id = registration.json()["id"]
    registered = await client.post(f"/api/cases/{case_id}/submit", headers=registrar_headers)
    assert registered.status_code == 200
    assert registered.json()["registrar_id"] == str(registrar.id)
    assert registered.json()["workflow_stage"] == "ASSIGNED_STAFF"
    assert registered.json()["status"] == "ASSIGNED"

    empty_submit = await client.post(f"/api/cases/{case_id}/opinion/submit", headers=officer_headers)
    assert empty_submit.status_code == 422
    first_version = await client.put(f"/api/cases/{case_id}/opinion", headers=officer_headers, json={"body": "SAMPLE first Legal Opinion version with sufficient detail."})
    assert first_version.status_code == 200
    assert first_version.json()["sections"]["conclusion"] == ""
    body_only_submit = await client.post(f"/api/cases/{case_id}/opinion/submit", headers=officer_headers)
    assert body_only_submit.status_code == 422
    assert "conclusion" in body_only_submit.json()["detail"].lower()
    structured_first_version = await client.put(f"/api/cases/{case_id}/opinion", headers=officer_headers, json={
        "legal_framework": "SAMPLE applicable statute and article.",
        "legal_analysis": "SAMPLE application to the recorded facts.",
        "conclusion": "SAMPLE — Yes, the requested treatment is permitted.",
        "recommendations": "SAMPLE document the treatment in the case file.",
    })
    assert structured_first_version.status_code == 200, structured_first_version.text
    assert structured_first_version.json()["sections"]["conclusion"].startswith("SAMPLE")
    sent = await client.post(f"/api/cases/{case_id}/opinion/submit", headers=officer_headers)
    assert sent.json()["workflow_stage"] == "SUPERVISOR"
    opinion_history = await client.get(f"/api/cases/{case_id}/reviews", headers=officer_headers)
    assert [(item["stage"], item["action"]) for item in opinion_history.json()] == [("ASSIGNED_STAFF", "SUBMIT")]
    director_early = await client.post(f"/api/cases/{case_id}/approval-action", headers=stage_headers["DIRECTOR"], json={"action": "APPROVE"})
    assert director_early.status_code == 404

    missing_reason = await client.post(f"/api/cases/{case_id}/approval-action", headers=stage_headers["SUPERVISOR"], json={"action": "RETURN_FOR_CORRECTION"})
    assert missing_reason.status_code == 422
    returned = await client.post(f"/api/cases/{case_id}/approval-action", headers=stage_headers["SUPERVISOR"], json={"action": "RETURN_FOR_CORRECTION", "comment": "Please address the missing statutory analysis."})
    assert returned.json()["status"] == "RETURNED_FOR_CORRECTION"
    assert returned.json()["workflow_stage"] == "ASSIGNED_STAFF"
    assert returned.json()["reference"] == registered.json()["reference"]

    second_version = await client.put(f"/api/cases/{case_id}/opinion", headers=officer_headers, json={
        "legal_framework": "SAMPLE applicable statute and article.",
        "legal_analysis": "SAMPLE corrected analysis including the requested statutory analysis.",
        "conclusion": "SAMPLE — Yes, the requested treatment is permitted after these corrections.",
        "recommendations": "SAMPLE retain the supporting decision in the file.",
    })
    assert second_version.json()["version_number"] == 3
    resubmitted = await client.post(f"/api/cases/{case_id}/opinion/submit", headers=officer_headers)
    assert resubmitted.status_code == 200, resubmitted.text
    for stage in ("SUPERVISOR", "DIRECTOR", "COMMISSIONER"):
        approved = await client.post(f"/api/cases/{case_id}/approval-action", headers=stage_headers[stage], json={"action": "APPROVE", "comment": f"Reviewed at {stage}."})
        assert approved.status_code == 200, approved.text
        expected = {"SUPERVISOR": "DIRECTOR", "DIRECTOR": "COMMISSIONER", "COMMISSIONER": "COMMISSIONER_GENERAL"}[stage]
        assert approved.json()["workflow_stage"] == expected
        assert approved.json()["status"] == "UNDER_REVIEW"
    cannot_approve_final = await client.post(f"/api/cases/{case_id}/approval-action", headers=stage_headers["COMMISSIONER_GENERAL"], json={"action": "APPROVE"})
    assert cannot_approve_final.status_code == 422
    cannot_return_at_final = await client.post(f"/api/cases/{case_id}/approval-action", headers=stage_headers["COMMISSIONER_GENERAL"], json={"action": "RETURN_FOR_CORRECTION", "comment": "Return is not permitted at signature stage."})
    assert cannot_return_at_final.status_code == 422
    signature_png = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + (1).to_bytes(4, "big") + (1).to_bytes(4, "big") + b"\x08\x06\x00\x00\x00" + b"\x00\x00\x00\x00IEND\xaeB`\x82"
    signature_saved = await client.put("/api/auth/me/signature", headers=stage_headers["COMMISSIONER_GENERAL"], files={"file": ("signature.png", signature_png, "image/png")})
    assert signature_saved.status_code == 200
    assert signature_saved.json()["configured"] is True
    assert signature_saved.json()["version"] == 1
    unauthorized_signature = await client.get("/api/auth/me/signature", headers=stage_headers["SUPERVISOR"])
    assert unauthorized_signature.status_code == 403
    signed = await client.post(f"/api/cases/{case_id}/approval-action", headers=stage_headers["COMMISSIONER_GENERAL"], json={"action": "SIGN"})
    assert signed.status_code == 200
    assert signed.json()["status"] == "COMPLETED"
    assert signed.json()["workflow_stage"] == "COMPLETED"
    assert signed.json()["registrar_id"] == str(registrar.id)
    versions = await client.get(f"/api/cases/{case_id}/opinion", headers=stage_headers["COMMISSIONER_GENERAL"])
    assert [version["version_number"] for version in versions.json()] == [1, 2, 3]
    history = await client.get(f"/api/cases/{case_id}/reviews", headers=stage_headers["COMMISSIONER_GENERAL"])
    assert [item["action"] for item in history.json()] == ["SUBMIT", "RETURN_FOR_CORRECTION", "SUBMIT", "APPROVE", "APPROVE", "APPROVE", "SIGN"], history.text
    assert history.json()[1]["comment"] == "Please address the missing statutory analysis."
    assert history.json()[-1]["signed_document_version"] == 3
    assert history.json()[-1]["signature_version"] == 1
    assert len(history.json()[-1]["signed_document_hash"]) == 64
    signed_document = next(item for item in signed.json()["attachments"] if item["document_category"] == "SIGNED_LEGAL_OPINION")
    downloaded = await client.get(f"/api/cases/{case_id}/documents/{signed_document['id']}", headers=stage_headers["COMMISSIONER_GENERAL"])
    assert downloaded.status_code == 200
    assert b"Signed electronically by" in downloaded.content
    assert b"Commissioner General signature" in downloaded.content
    immutable_signed_bytes = downloaded.content
    replacement = await client.put("/api/auth/me/signature", headers=stage_headers["COMMISSIONER_GENERAL"], files={"file": ("replacement.png", signature_png, "image/png")})
    assert replacement.status_code == 200
    assert replacement.json()["version"] == 2
    unchanged_download = await client.get(f"/api/cases/{case_id}/documents/{signed_document['id']}", headers=stage_headers["COMMISSIONER_GENERAL"])
    assert unchanged_download.content == immutable_signed_bytes


@pytest.mark.asyncio
async def test_assignment_edit_does_not_change_approval_stage_or_status(client, db_session):
    registrar = await make_user(db_session, "assignment-stage-registrar@example.test", "ASSIGNED_STAFF")
    officer = await make_user(db_session, "assignment-stage-officer@example.test", "ASSIGNED_STAFF")
    replacement_officer = await make_user(db_session, "assignment-stage-officer2@example.test", "ASSIGNED_STAFF")
    supervisor = await make_user(db_session, "assignment-stage-supervisor@example.test", "SUPERVISOR")
    headers = await token_for(client, registrar.email)
    reviewer_headers = await token_for(client, supervisor.email)
    draft = await client.post("/api/cases", headers=headers, json={**external_case(), "assigned_officer_id": str(officer.id), "supervisor_id": str(supervisor.id)})
    case_id = draft.json()["id"]
    updated_draft = await client.patch(f"/api/cases/{case_id}", headers=headers, json={**external_case(), "assigned_officer_id": str(officer.id), "supervisor_id": str(supervisor.id), "expected_version": draft.json()["version"]})
    assert updated_draft.status_code == 200, updated_draft.text
    registered = await client.post(f"/api/cases/{case_id}/submit", headers=headers)
    assert registered.status_code == 200, registered.text
    # At initial assignment, changing the named Legal Officer does not alter the approval state.
    updated = await client.post(f"/api/cases/{case_id}/assignment", headers=reviewer_headers, json={"assigned_officer_id": str(replacement_officer.id), "supervisor_id": str(supervisor.id)})
    assert updated.status_code == 200
    assert updated.json()["status"] == registered.json()["status"] == "ASSIGNED"
    assert updated.json()["workflow_stage"] == registered.json()["workflow_stage"] == "ASSIGNED_STAFF"


@pytest.mark.asyncio
async def test_related_case_search_ranks_by_weighted_similarity_and_hides_drafts(client, db_session):
    registrar = await make_user(db_session, "related-search@example.test", "ASSIGNED_STAFF")
    officer = await make_user(db_session, "related-officer@example.test", "ASSIGNED_STAFF")
    supervisor = await make_user(db_session, "related-supervisor@example.test", "SUPERVISOR")
    commissioner_general = await make_user(db_session, "related-cg@example.test", "COMMISSIONER_GENERAL")
    headers = await token_for(client, registrar.email)
    officer_headers = await token_for(client, officer.email)
    assignment = {"assigned_officer_id": str(officer.id), "supervisor_id": str(supervisor.id)}

    strong = {
        **external_case("Customs classification and valuation review"),
        "description": "A fictional customs classification dispute involving valuation of imported equipment.",
        "legal_question": "How should customs classification and valuation rules apply to imported equipment?",
    }
    weak = {
        **external_case("Customs compliance: employment conduct question"),
        "legal_work_category_code": "EMPLOYMENT",
        "request_type_code": "EMPLOYMENT_STAFF_DISCIPLINARY_MATTER",
        "request_type": "Staff Disciplinary Matter",
        "description": "A fictional employment conduct matter.",
        "legal_question": "What process applies to a workplace disciplinary hearing?",
    }
    from uuid import UUID
    ids = []
    for data in (strong, weak):
        draft = await client.post("/api/cases", headers=headers, json={**data, **assignment})
        assert draft.status_code == 201, draft.text
        saved = await client.patch(f"/api/cases/{draft.json()['id']}", headers=headers, json={**data, **assignment, "expected_version": draft.json()["version"]})
        assert saved.status_code == 200, saved.text
        submitted = await client.post(f"/api/cases/{draft.json()['id']}/submit", headers=headers)
        assert submitted.status_code == 200, submitted.text
        ids.append(submitted.json()["id"])

    for case_id in ids:
        case = await db_session.get(CaseRecord, UUID(case_id))
        assert case is not None
        case.status = "COMPLETED"
        case.workflow_stage = "COMPLETED"
        opinion = LegalOpinionVersion(
            case_id=case.id,
            version_number=1,
            body="SAMPLE approved legal opinion for precedent-search verification.",
            created_by_id=officer.id,
        )
        db_session.add(opinion)
        await db_session.flush()
        db_session.add(
            CaseReview(
                case_id=case.id,
                stage="COMMISSIONER_GENERAL",
                action="SIGN",
                actor_id=commissioner_general.id,
                opinion_version_id=opinion.id,
                signed_document_version=1,
                signed_document_hash="a" * 64,
                signature_version=1,
            )
        )

    open_case = await client.post(
        "/api/cases",
        headers=headers,
        json={**strong, "title": "Open customs review", **assignment},
    )
    assert open_case.status_code == 201, open_case.text
    open_case_update = await client.patch(
        f"/api/cases/{open_case.json()['id']}",
        headers=headers,
        json={**strong, "title": "Open customs review", **assignment, "expected_version": open_case.json()["version"]},
    )
    assert open_case_update.status_code == 200, open_case_update.text
    open_case_submitted = await client.post(
        f"/api/cases/{open_case.json()['id']}/submit",
        headers=headers,
    )
    assert open_case_submitted.status_code == 200, open_case_submitted.text

    unsigned_case = await client.post("/api/cases", headers=headers, json={**strong, "title": "Completed customs review without signature", **assignment})
    assert unsigned_case.status_code == 201, unsigned_case.text
    unsigned_update = await client.patch(
        f"/api/cases/{unsigned_case.json()['id']}",
        headers=headers,
        json={**strong, "title": "Completed customs review without signature", **assignment, "expected_version": unsigned_case.json()["version"]},
    )
    assert unsigned_update.status_code == 200, unsigned_update.text
    unsigned_submitted = await client.post(f"/api/cases/{unsigned_case.json()['id']}/submit", headers=headers)
    assert unsigned_submitted.status_code == 200, unsigned_submitted.text
    unsigned_record = await db_session.get(CaseRecord, UUID(unsigned_submitted.json()["id"]))
    assert unsigned_record is not None
    unsigned_record.status = "COMPLETED"
    unsigned_record.workflow_stage = "COMPLETED"

    private_draft = await client.post("/api/cases", headers=headers, json={**strong, "title": "Unsaved customs review"})
    assert private_draft.status_code == 201
    visible_draft = await client.post("/api/cases", headers=officer_headers, json={**strong, "title": "Draft by the assigned researcher: customs review"})
    assert visible_draft.status_code == 201

    current = {**strong, "title": "New customs valuation and classification matter", "legal_question": "How should customs valuation rules apply to the classification of imported equipment?"}
    current_draft = await client.post("/api/cases", headers=headers, json={**current, **assignment})
    assert current_draft.status_code == 201
    current_update = await client.patch(f"/api/cases/{current_draft.json()['id']}", headers=headers, json={**current, **assignment, "expected_version": current_draft.json()["version"]})
    assert current_update.status_code == 200, current_update.text
    current_case = await client.post(f"/api/cases/{current_draft.json()['id']}/submit", headers=headers)
    assert current_case.status_code == 200, current_case.text

    ranked = await client.post("/api/cases/related/search", headers=officer_headers, json={"case_id": current_case.json()["id"]})
    assert ranked.status_code == 200, ranked.text
    results = ranked.json()["results"]
    assert results, ranked.text
    assert results[0]["case_id"] == ids[0]
    assert results[0]["score"] > results[1]["score"]
    assert all(item["approved_opinion"] for item in results)
    assert all(item["material_type"] == "Approved Legal Opinion" for item in results)
    assert open_case_submitted.json()["id"] not in {item["case_id"] for item in results}
    assert unsigned_submitted.json()["id"] not in {item["case_id"] for item in results}
    assert private_draft.json()["id"] not in {item["case_id"] for item in results}
    assert visible_draft.json()["id"] not in {item["case_id"] for item in results}
    assert "research aid" in ranked.json()["ranking_method"]
    assert "limited to records you can access" in ranked.json()["ranking_method"]

    # Extracted document text participates in both candidate retrieval and X's
    # documented 5% ranking weight; pending extraction must not be searched.
    from app.cases.models import CaseAttachment
    db_session.add_all([
        CaseAttachment(case_id=UUID(current_case.json()["id"]), original_filename="source.txt", storage_key="c" * 32, content_type="text/plain", size_bytes=40, uploaded_by_id=registrar.id, extraction_status="COMPLETED", extracted_text="distinctive customs valuation evidence phrase"),
        CaseAttachment(case_id=UUID(ids[0]), original_filename="completed.txt", storage_key="a" * 32, content_type="text/plain", size_bytes=40, uploaded_by_id=registrar.id, extraction_status="COMPLETED", extracted_text="distinctive customs valuation evidence phrase"),
        CaseAttachment(case_id=UUID(ids[1]), original_filename="pending.txt", storage_key="b" * 32, content_type="text/plain", size_bytes=40, uploaded_by_id=registrar.id, extraction_status="PENDING", extracted_text="distinctive customs valuation evidence phrase"),
    ])
    await db_session.commit()
    db_session.expire_all()
    document_search = await client.post("/api/cases/related/search", headers=officer_headers, json={"case_id": current_case.json()["id"]})
    assert document_search.status_code == 200, document_search.text
    document_results = document_search.json()["results"]
    assert any(item["case_id"] == ids[0] for item in document_results), document_results
    completed_result = next(item for item in document_results if item["case_id"] == ids[0])
    pending_result = next(item for item in document_results if item["case_id"] == ids[1])
    assert "Supporting text documents" in completed_result["matched_on"]
    assert "Supporting text documents" not in pending_result["matched_on"]
    assert completed_result["score"] > pending_result["score"]
    linked = await client.post(f"/api/cases/{current_case.json()['id']}/related/{ids[0]}", headers=officer_headers)
    assert linked.status_code == 201, linked.text
    ranked_again = await client.post("/api/cases/related/search", headers=officer_headers, json={"case_id": current_case.json()["id"]})
    assert next(item for item in ranked_again.json()["results"] if item["case_id"] == ids[0])["linked"] is True
    unlinked = await client.delete(f"/api/cases/{current_case.json()['id']}/related/{ids[0]}", headers=officer_headers)
    assert unlinked.status_code == 204
    outsider = await make_user(db_session, "related-outsider@example.test", "ASSIGNED_STAFF")
    outsider_headers = await token_for(client, outsider.email)
    protected = await client.post("/api/cases/related/search", headers=outsider_headers, json={"case_id": current_case.json()["id"]})
    assert protected.status_code == 404


@pytest.mark.asyncio
async def test_draft_registrar_can_search_separate_verified_library_articles(client, db_session):
    from uuid import uuid4
    from app.legal_library.models import LibraryArticle, LibraryDocument

    registrar = await make_user(db_session, "research-draft-owner@example.test", "ASSIGNED_STAFF")
    headers = await token_for(client, registrar.email)
    draft_data = external_case("Regulatory notice and payment deadline review")
    draft_data["description"] = "The department received a regulatory notice about a payment deadline."
    draft_data["legal_question"] = "How does the regulatory notice affect the payment deadline?"
    draft = await client.post("/api/cases", headers=headers, json=draft_data)
    assert draft.status_code == 201, draft.text

    document = LibraryDocument(
        title="Local Test Instrument", instrument_number="TEST-42", document_type="LAW", legal_status="UNKNOWN",
        original_filename="source.pdf", storage_key=uuid4().hex, content_type="application/pdf", size_bytes=16,
        sha256=uuid4().hex + uuid4().hex[:32], extraction_status="FAILED", import_status="PUBLISHED",
        created_by_id=registrar.id, updated_by_id=registrar.id,
    )
    db_session.add(document)
    await db_session.flush()
    article = LibraryArticle(
        document_id=document.id, article_number="12", heading="Payment deadline after notice",
        text="A regulatory notice changes the applicable payment deadline.", language="English",
        verification_status="VERIFIED", sort_order=1, created_by_id=registrar.id, updated_by_id=registrar.id,
    )
    db_session.add(article)
    await db_session.commit()

    response = await client.post("/api/cases/related/search", headers=headers, json={"case_id": draft.json()["id"]})
    assert response.status_code == 200, response.text
    body = response.json()
    assert "results" in body and "legal_materials" in body
    assert any(item["article_id"] == str(article.id) for item in body["legal_materials"])
    assert all("article_id" not in item for item in body["results"])


@pytest.mark.asyncio
async def test_one_drafts_area_groups_registration_and_assigned_opinion_work(client, db_session):
    registrar = await make_user(db_session, "drafts-registrar@example.test", "ASSIGNED_STAFF")
    officer = await make_user(db_session, "drafts-officer@example.test", "ASSIGNED_STAFF")
    supervisor = await make_user(db_session, "drafts-supervisor@example.test", "SUPERVISOR")
    registrar_headers = await token_for(client, registrar.email)
    officer_headers = await token_for(client, officer.email)
    supervisor_headers = await token_for(client, supervisor.email)

    registration_draft = await client.post("/api/cases", headers=registrar_headers, json={**external_case("Registration draft"), "registration_step": 2})
    assignment = {"assigned_officer_id": str(officer.id), "supervisor_id": str(supervisor.id)}
    submitted_draft = await client.post("/api/cases", headers=registrar_headers, json={**external_case("Opinion work"), **assignment})
    update = await client.patch(f"/api/cases/{submitted_draft.json()['id']}", headers=registrar_headers, json={**external_case("Opinion work"), **assignment, "expected_version": submitted_draft.json()["version"]})
    assert update.status_code == 200, update.text
    registered = await client.post(f"/api/cases/{submitted_draft.json()['id']}/submit", headers=registrar_headers)
    assert registered.status_code == 200, registered.text

    registrar_work = await client.get("/api/cases/drafts", headers=registrar_headers)
    assert registrar_work.status_code == 200
    assert [(item["id"], item["draft_type"]) for item in registrar_work.json()] == [(registration_draft.json()["id"], "REGISTRATION")]
    officer_work = await client.get("/api/cases/drafts", headers=officer_headers)
    assert officer_work.status_code == 200
    assert len(officer_work.json()) == 1
    assert officer_work.json()[0]["draft_type"] == "LEGAL_OPINION"
    assert officer_work.json()[0]["href"] == f"/cases/{submitted_draft.json()['id']}"
    assert (await client.get("/api/cases/drafts", headers=supervisor_headers)).status_code == 403


@pytest.mark.asyncio
async def test_download_rejects_path_like_storage_key(client, db_session, monkeypatch, tmp_path):
    from app.cases.models import CaseAttachment
    from app.config import settings

    await make_user(db_session, "path-owner@example.test", "ASSIGNED_STAFF")
    headers = await token_for(client, "path-owner@example.test")
    monkeypatch.setattr(settings, "case_upload_dir", tmp_path)
    draft = await client.post("/api/cases", headers=headers, json=external_case())
    case_id = draft.json()["id"]
    upload = await client.post(
        f"/api/cases/{case_id}/documents", headers=headers,
        files={"file": ("safe.txt", b"SAMPLE confidential", "text/plain")},
    )
    attachment_id = upload.json()["attachments"][0]["id"]
    attachment = await db_session.get(CaseAttachment, __import__("uuid").UUID(attachment_id))
    attachment.storage_key = "..\\outside-secret"
    await db_session.commit()

    response = await client.get(f"/api/cases/{case_id}/documents/{attachment_id}", headers=headers)
    assert response.status_code == 404
    assert "outside-secret" not in response.text


@pytest.mark.asyncio
async def test_non_registrar_cannot_edit_or_submit_draft(client, db_session):
    await make_user(db_session, "draft-owner@example.test", "ASSIGNED_STAFF")
    await make_user(db_session, "draft-outsider@example.test", "ASSIGNED_STAFF")
    owner = await token_for(client, "draft-owner@example.test")
    outsider = await token_for(client, "draft-outsider@example.test")
    draft = await client.post("/api/cases", headers=owner, json={"source": "EXTERNAL"})
    case_id = draft.json()["id"]

    edit = await client.patch(f"/api/cases/{case_id}", headers=outsider, json=external_case())
    submit = await client.post(f"/api/cases/{case_id}/submit", headers=outsider)
    assert edit.status_code == 404
    assert submit.status_code == 404


@pytest.mark.asyncio
async def test_upload_rejects_spoofed_content_and_oversize_file(client, db_session, monkeypatch, tmp_path):
    from app.config import settings

    await make_user(db_session, "upload-owner@example.test", "ASSIGNED_STAFF")
    headers = await token_for(client, "upload-owner@example.test")
    monkeypatch.setattr(settings, "case_upload_dir", tmp_path)
    draft = await client.post("/api/cases", headers=headers, json={"source": "EXTERNAL"})
    case_id = draft.json()["id"]

    spoofed = await client.post(
        f"/api/cases/{case_id}/documents", headers=headers,
        files={"file": ("spoof.pdf", b"this is not a PDF", "application/pdf")},
    )
    assert spoofed.status_code == 415

    monkeypatch.setattr(settings, "case_upload_max_bytes", 8)
    oversized = await client.post(
        f"/api/cases/{case_id}/documents", headers=headers,
        files={"file": ("oversized.txt", b"123456789", "text/plain")},
    )
    assert oversized.status_code == 413


@pytest.mark.asyncio
async def test_validation_error_does_not_echo_sensitive_submitted_value(client, db_session):
    await make_user(db_session, "validation@example.test", "ASSIGNED_STAFF")
    headers = await token_for(client, "validation@example.test")
    secret_value = "confidential-case-contact"
    response = await client.post(
        "/api/cases", headers=headers,
        json={**external_case(), "email": secret_value},
    )

    assert response.status_code == 422
    assert secret_value not in response.text
    assert "input" not in response.text


@pytest.mark.asyncio
async def test_catalogue_has_hierarchical_org_and_categorized_legal_and_tax_options(client, db_session):
    await make_user(db_session, "catalogue@example.test", "ASSIGNED_STAFF")
    headers = await token_for(client, "catalogue@example.test")
    response = await client.get("/api/cases/catalogues", headers=headers)
    assert response.status_code == 200
    catalogue = response.json()
    assert len(catalogue["legal_work_categories"]) == 15
    assert all(item["category_code"] in {category["code"] for category in catalogue["legal_work_categories"]} for item in catalogue["request_types"])
    assert {item["code"] for item in catalogue["tax_regimes"]} == {"DOMESTIC", "LOCAL", "CUSTOMS_LEVIES", "OTHER_REVENUE"}
    units = {item["code"]: item for item in catalogue["organizational_units"]}
    assert units["CSD_OPS"]["parent_id"] == units["CSD"]["id"]
    assert units["DTD_AUDIT"]["parent_id"] == units["DTD"]["id"]
    assert units["CSD"]["verification_status"] == "AWAITING_CONFIRMATION"
    assert {"LEGAL", "CSD", "DTD", "FINANCE"} <= {item["code"] for item in catalogue["departments"]}


@pytest.mark.asyncio
async def test_internal_division_relationship_and_requester_identity_are_validated(client, db_session):
    await make_user(db_session, "unit-requester@example.test", "ASSIGNED_STAFF")
    headers = await token_for(client, "unit-requester@example.test")
    from app.departments.models import Department
    parent = await db_session.scalar(__import__("sqlalchemy").select(Department).where(Department.code == "CSD"))
    child = await db_session.scalar(__import__("sqlalchemy").select(Department).where(Department.code == "CSD_OPS"))
    wrong_child = await db_session.scalar(__import__("sqlalchemy").select(Department).where(Department.code == "DTD_AUDIT"))
    base = {"source": "INTERNAL", "requesting_department_id": str(parent.id), "requesting_officer": "SAMPLE Officer", "requesting_party_name": "Customs operations unit", "legal_work_category_code": "LEGAL_ADVICE", "request_type_code": "LEGAL_ADVICE_FORMAL_LEGAL_OPINION", "title": "SAMPLE internal request", "description": "A fictional internal request for legal review.", "legal_question": "How does a fictional rule apply?"}
    bad = await client.post("/api/cases", headers=headers, json={**base, "division_id": str(wrong_child.id)})
    assert bad.status_code == 422
    good = await client.post("/api/cases", headers=headers, json={**base, "division_id": str(child.id)})
    assert good.status_code == 201, good.text
    assert good.json()["requesting_party_name"] == "Customs operations unit"
    assert good.json()["requesting_officer"] == "SAMPLE Officer"


@pytest.mark.asyncio
async def test_multiple_affected_parties_correspondence_tax_types_and_periods_round_trip(client, db_session):
    await make_user(db_session, "detail-requester@example.test", "ASSIGNED_STAFF")
    headers = await token_for(client, "detail-requester@example.test")
    data = {
        **external_case(),
        "tax_related": True,
        "tax_regime_code": "DOMESTIC",
        "tax_type_codes": ["DOMESTIC_VALUE_ADDED_TAX_VAT", "DOMESTIC_CORPORATE_INCOME_TAX_CIT"],
        "tax_periods": ["2024", "2025"],
        "disputed_principal": "100.00", "disputed_penalties": "10.00", "disputed_interest": "2.00",
        "affected_parties": [
            {"role": "TAXPAYER", "name": "SAMPLE Taxpayer Ltd", "party_type": "ORGANISATION"},
            {"role": "REPRESENTATIVE", "name": "SAMPLE Counsel", "party_type": "INDIVIDUAL"},
        ],
        "correspondence": [{"correspondence_date": "2026-11-20", "direction": "INCOMING", "sender": "SAMPLE Taxpayer Ltd", "recipient": "RRA Legal", "channel": "EMAIL", "reference_number": "SAMPLE-REF", "subject": "Request for advice"}],
    }
    created = await client.post("/api/cases", headers=headers, json=data)
    assert created.status_code == 201, created.text
    case_id = created.json()["id"]
    listed = await client.get("/api/cases", headers=headers)
    assert listed.status_code == 200, listed.text
    assert any(item["id"] == case_id for item in listed.json())
    detail = await client.get(f"/api/cases/{case_id}", headers=headers)
    assert len(detail.json()["affected_parties"]) == 2
    assert len(detail.json()["correspondence"]) == 1
    assert detail.json()["tax_type_codes"] == data["tax_type_codes"]
    assert detail.json()["tax_periods"] == ["2024", "2025"]
    assert str(detail.json()["amount_in_dispute"]) == "112.00"


@pytest.mark.asyncio
async def test_urgent_deadline_other_request_and_privilege_requirements(client, db_session):
    await make_user(db_session, "policy-check@example.test", "ASSIGNED_STAFF")
    headers = await token_for(client, "policy-check@example.test")
    urgent = await client.post("/api/cases", headers=headers, json={**external_case(), "priority": "URGENT"})
    assert urgent.status_code == 422
    deadline = await client.post("/api/cases", headers=headers, json={**external_case(), "statutory_deadline": "2026-12-15"})
    assert deadline.status_code == 422
    other = {**external_case(), "legal_work_category_code": "OTHER", "request_type_code": "OTHER_OTHER_LEGAL_MATTER", "request_type": "Other Legal Matter"}
    draft = await client.post("/api/cases", headers=headers, json=other)
    submitted = await client.post(f"/api/cases/{draft.json()['id']}/submit", headers=headers)
    assert submitted.status_code == 422
    privileged = await client.post("/api/cases", headers=headers, json={**external_case(), "legal_privileged": True, "privilege_reviewed": True})
    assert privileged.status_code == 403


@pytest.mark.asyncio
async def test_assigned_legal_officer_can_add_verified_source_and_registrar_cannot(client, db_session):
    registrar = await make_user(db_session, "source-registrar@example.test", "ASSIGNED_STAFF")
    supervisor = await make_user(db_session, "source-supervisor@example.test", "SUPERVISOR")
    officer = await make_user(db_session, "source-officer@example.test", "ASSIGNED_STAFF")
    supervisor_headers = await token_for(client, "source-supervisor@example.test")
    officer_headers = await token_for(client, "source-officer@example.test")
    registrar_headers = await token_for(client, "source-registrar@example.test")
    draft = await client.post("/api/cases", headers=registrar_headers, json={**external_case(), "assigned_officer_id": str(officer.id), "supervisor_id": str(supervisor.id)})
    case_id = draft.json()["id"]
    submitted = await client.post(f"/api/cases/{case_id}/submit", headers=registrar_headers)
    assert submitted.status_code == 200
    assert submitted.json()["registrar_id"] == str(registrar.id)
    assigned = await client.post(f"/api/cases/{case_id}/assignment", headers=supervisor_headers, json={"assigned_officer_id": str(officer.id), "supervisor_id": str(supervisor.id)})
    assert assigned.status_code == 200
    denied = await client.post(f"/api/cases/{case_id}/legal-sources", headers=registrar_headers, json={"law_or_regulation": "SAMPLE Act, Article 4", "reference_type": "LEGISLATION"})
    assert denied.status_code == 403
    added = await client.post(f"/api/cases/{case_id}/legal-sources", headers=officer_headers, json={"law_or_regulation": "SAMPLE Court judgment", "reference_type": "JUDGMENT", "article": "Case No. 001"})
    assert added.status_code == 201, added.text
    assert added.json()["verified_by_id"] is None
    assert added.json()["manually_added"] is True
    assert added.json()["verified_at"] is None
