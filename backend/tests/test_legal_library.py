import pytest

from app.security.passwords import hash_password
from app.users.models import User
from app.legal_library.router import _article_suggestions


def test_article_extraction_skips_contents_pages_and_keeps_complete_wording():
    source = """Official Gazette
TABLE OF CONTENTS
Article One: Purpose of this Law
Article 2: Scope of this Law
\f
Having reviewed the existing legislation,
ADOPTS:
CHAPTER ONE: GENERAL PROVISIONS
Article One: Purpose of this Law
This Law establishes taxes on income and describes the purpose of the legal instrument.
Article 2: Scope of this Law
This law relates to the following taxes on income and applies to persons described in this section.
"""

    articles = _article_suggestions(source)

    assert [number for number, _, _ in articles] == ["1", "2"]
    assert "This Law establishes taxes on income" in articles[0][2]
    assert "This law relates to the following taxes on income" in articles[1][2]


async def create_user(db, email: str, role: str) -> User:
    user = User(email=email, full_name=email.split("@")[0], password_hash=hash_password("SAMPLE-Only-Password-123"), role=role, is_active=True, is_sample=True)
    db.add(user)
    await db.commit()
    return user


async def auth(client, email: str) -> dict[str, str]:
    response = await client.post("/api/auth/login", json={"email": email, "password": "SAMPLE-Only-Password-123"})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.mark.asyncio
async def test_library_search_requires_authentication(client):
    response = await client.get("/api/legal-library/search")
    # The shared HTTPBearer dependency rejects missing credentials as 403.
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_only_admin_can_import_library_pdf(client, db_session):
    await create_user(db_session, "library-staff@example.test", "ASSIGNED_STAFF")
    headers = await auth(client, "library-staff@example.test")
    response = await client.post("/api/legal-library/admin/import/pdf", headers=headers, files={"file": ("source.pdf", b"%PDF-1.4 invalid", "application/pdf")})
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_admin_pdf_import_review_publish_search_and_article_reference(client, db_session):
    await create_user(db_session, "library-admin@example.test", "ADMIN")
    headers = await auth(client, "library-admin@example.test")
    imported = await client.post("/api/legal-library/admin/import/pdf", headers=headers, files={"file": ("source.pdf", b"%PDF-1.4 invalid", "application/pdf")})
    assert imported.status_code == 201
    item = imported.json()["items"][0]
    document_id = item["document_id"]
    assert item["status"] == "PENDING_REVIEW"

    article = await client.post(f"/api/legal-library/admin/documents/{document_id}/articles", headers=headers, json={
        "article_number": "12", "heading": "Illustrative article", "text": "Exact illustrative source text for a test only.", "detailed_description": "Illustrative description based only on the source wording.", "verification_status": "VERIFIED",
    })
    assert article.status_code == 201
    assert article.json()["detailed_description"] == "Illustrative description based only on the source wording."
    edited_article = await client.patch(f"/api/legal-library/admin/articles/{article.json()['id']}", headers=headers, json={
        "article_number": "12", "heading": "Illustrative article", "text": "Exact illustrative source text for a test only.", "detailed_description": "Updated source-based explanation.", "verification_status": "VERIFIED",
    })
    assert edited_article.status_code == 200
    assert edited_article.json()["detailed_description"] == "Updated source-based explanation."

    updated = await client.patch(f"/api/legal-library/admin/documents/{document_id}", headers=headers, json={
        "title": "Illustrative Test Instrument", "instrument_number": "TEST-001", "year": 2026,
        "document_type": "LAW", "legal_status": "UNKNOWN", "import_status": "PUBLISHED",
        "collection_category": "01_Primary_Tax_Legislation", "publication_date": "2026-01-10", "effective_date": "2026-02-01",
    })
    assert updated.status_code == 200
    found = await client.get("/api/legal-library/search?q=12", headers=headers)
    assert found.status_code == 200
    results = found.json()["results"]
    assert found.json()["applicability_counts"] == {"IN_FORCE": 0, "AMENDED_HISTORICAL": 0, "ALL_DOCUMENTS": 1}
    assert any(result["result_type"] == "ARTICLE" and result["article"]["article_number"] == "12" for result in results)
    category = await client.get("/api/legal-library/search?collection_category=01_Primary_Tax_Legislation", headers=headers)
    assert any(result["document"]["id"] == document_id for result in category.json()["results"])
    published = await client.get("/api/legal-library/search?published_after=2026-01-01&published_before=2026-01-31", headers=headers)
    assert any(result["document"]["id"] == document_id for result in published.json()["results"])
    effective = await client.get("/api/legal-library/search?effective_after=2026-02-01", headers=headers)
    assert any(result["document"]["id"] == document_id for result in effective.json()["results"])


@pytest.mark.asyncio
async def test_library_applicability_domain_and_document_type_facets(client, db_session):
    await create_user(db_session, "library-facets-admin@example.test", "ADMIN")
    headers = await auth(client, "library-facets-admin@example.test")
    records = [
        ("Income Tax Law No. 12/2024", "LAW", "IN_FORCE", "Income Tax"),
        ("Commissioner General's Instructions No 01/2017", "LAW", "AMENDED", "Tax Procedures"),
        ("Ministerial Order on VAT", "ORDER", "REPEALED", "VAT"),
    ]
    ids = []
    for index, (title, doc_type, status, domain) in enumerate(records):
        imported = await client.post("/api/legal-library/admin/import/pdf", headers=headers, files={"file": (f"facet-{index}.pdf", f"%PDF-1.4 invalid {index}".encode(), "application/pdf")})
        assert imported.status_code == 201
        document_id = imported.json()["items"][0]["document_id"]
        ids.append(document_id)
        updated = await client.patch(f"/api/legal-library/admin/documents/{document_id}", headers=headers, json={
            "title": title, "document_type": doc_type, "legal_status": status, "legal_domain": domain,
            "import_status": "PUBLISHED",
        })
        assert updated.status_code == 200

    all_docs = await client.get("/api/legal-library/search?applicability=ALL_DOCUMENTS", headers=headers)
    assert all_docs.status_code == 200
    assert all_docs.json()["applicability_counts"] == {"IN_FORCE": 1, "AMENDED_HISTORICAL": 2, "ALL_DOCUMENTS": 3}
    in_force = await client.get("/api/legal-library/search?applicability=IN_FORCE", headers=headers)
    assert {result["document"]["id"] for result in in_force.json()["results"]} == {ids[0]}
    instructions = await client.get("/api/legal-library/search?document_type=CG_RULES_RULINGS_INSTRUCTIONS", headers=headers)
    assert {result["document"]["id"] for result in instructions.json()["results"]} == {ids[1]}
    vat = await client.get("/api/legal-library/search?tax_domain=VAT_EXEMPTIONS", headers=headers)
    assert {result["document"]["id"] for result in vat.json()["results"]} == {ids[2]}


@pytest.mark.asyncio
async def test_admin_can_safely_store_oversize_pdf_without_memory_extraction(client, db_session, monkeypatch, tmp_path):
    from app.config import settings

    monkeypatch.setattr(settings, "legal_library_upload_dir", tmp_path)
    await create_user(db_session, "library-large-admin@example.test", "ADMIN")
    headers = await auth(client, "library-large-admin@example.test")
    payload = b"%PDF-1.7\n" + b"x" * (25 * 1024 * 1024 + 128)
    response = await client.post(
        "/api/legal-library/admin/import/pdf",
        headers=headers,
        files={"file": ("large-source.pdf", payload, "application/pdf")},
    )
    assert response.status_code == 201
    item = response.json()["items"][0]
    assert item["status"] == "PENDING_REVIEW"
    assert "deferred" in item["message"]
    document = await client.get(f"/api/legal-library/documents/{item['document_id']}", headers=headers)
    assert document.status_code == 200
    assert document.json()["size_bytes"] == len(payload)
    assert document.json()["extraction_status"] == "PENDING"
    assert "deferred" in document.json()["extraction_error"]
    original = await client.get(f"/api/legal-library/documents/{item['document_id']}/file", headers=headers)
    assert original.status_code == 200
    assert len(original.content) == len(payload)


@pytest.mark.asyncio
async def test_zip_import_reports_unsupported_and_invalid_files(client, db_session):
    import io
    import zipfile

    await create_user(db_session, "library-zip-admin@example.test", "ADMIN")
    headers = await auth(client, "library-zip-admin@example.test")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("nested/readme.txt", "unsupported")
        archive.writestr("nested/broken.pdf", "%PDF-invalid")
        archive.writestr("../unsafe.pdf", "%PDF-invalid")
    response = await client.post("/api/legal-library/admin/import/zip", headers=headers, files={"file": ("import.zip", stream.getvalue(), "application/zip")})
    assert response.status_code == 201
    statuses = {item["status"] for item in response.json()["items"]}
    assert "UNSUPPORTED" in statuses and "FAILED" in statuses
