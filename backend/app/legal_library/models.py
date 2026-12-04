import uuid
from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class LibraryDocument(Base):
    __tablename__ = "legal_library_documents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    instrument_number: Mapped[str | None] = mapped_column(String(160))
    year: Mapped[int | None] = mapped_column(Integer)
    document_type: Mapped[str] = mapped_column(String(32), nullable=False, default="OTHER")
    enacted_date: Mapped[date | None] = mapped_column(Date)
    publication_date: Mapped[date | None] = mapped_column(Date)
    effective_date: Mapped[date | None] = mapped_column(Date)
    gazette_reference: Mapped[str | None] = mapped_column(String(240))
    issuing_authority: Mapped[str | None] = mapped_column(String(240))
    language: Mapped[str | None] = mapped_column(String(32))
    legal_domain: Mapped[str | None] = mapped_column(String(160))
    legal_status: Mapped[str] = mapped_column(String(32), nullable=False, default="UNKNOWN")
    source_url: Mapped[str | None] = mapped_column(String(2048))
    source_website: Mapped[str | None] = mapped_column(String(255))
    collection_category: Mapped[str | None] = mapped_column(String(80))
    available_languages: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    english_text: Mapped[str | None] = mapped_column(Text)
    english_text_status: Mapped[str] = mapped_column(String(24), nullable=False, default="REVIEW_REQUIRED")
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False, default="application/pdf")
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    extracted_text: Mapped[str | None] = mapped_column(Text)
    extraction_status: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    extraction_method: Mapped[str | None] = mapped_column(String(24))
    extraction_error: Mapped[str | None] = mapped_column(String(240))
    extraction_attempted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    import_status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING_REVIEW")
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    previous_version_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("legal_library_documents.id"))
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    updated_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    articles: Mapped[list["LibraryArticle"]] = relationship(back_populates="document", cascade="all, delete-orphan", order_by="LibraryArticle.sort_order")

    @property
    def suggested_title(self) -> str | None:
        if not self.extracted_text:
            return None
        for line in self.extracted_text.splitlines()[:30]:
            candidate = " ".join(line.split()).strip(" -–—")
            if 12 <= len(candidate) <= 500:
                return candidate
        return None


class LibraryArticle(Base):
    __tablename__ = "legal_library_articles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("legal_library_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    article_number: Mapped[str] = mapped_column(String(80), nullable=False)
    heading: Mapped[str | None] = mapped_column(String(500))
    text: Mapped[str] = mapped_column(Text, nullable=False)
    detailed_description: Mapped[str | None] = mapped_column(Text)
    chapter_or_section: Mapped[str | None] = mapped_column(String(240))
    page_number: Mapped[int | None] = mapped_column(Integer)
    language: Mapped[str | None] = mapped_column(String(32))
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False, default="NEEDS_REVIEW")
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    updated_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    document: Mapped[LibraryDocument] = relationship(back_populates="articles")


class LibraryImport(Base):
    __tablename__ = "legal_library_imports"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    import_type: Mapped[str] = mapped_column(String(12), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="COMPLETED")
    summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class LibraryImportItem(Base):
    __tablename__ = "legal_library_import_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    import_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("legal_library_imports.id", ondelete="CASCADE"), nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    message: Mapped[str | None] = mapped_column(String(500))
    document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("legal_library_documents.id"))
    source_url: Mapped[str | None] = mapped_column(String(2048))
    sha256: Mapped[str | None] = mapped_column(String(64))
    source_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class LibraryRelation(Base):
    __tablename__ = "legal_library_relations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("legal_library_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    target_document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("legal_library_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    relation_type: Mapped[str] = mapped_column(String(24), nullable=False)
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class LibraryAuditEvent(Base):
    __tablename__ = "legal_library_audit_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(48), nullable=False)
    record_type: Mapped[str] = mapped_column(String(24), nullable=False)
    record_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
