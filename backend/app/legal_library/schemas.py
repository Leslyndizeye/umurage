import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class LibraryArticleInput(BaseModel):
    article_number: str = Field(min_length=1, max_length=80)
    heading: str | None = Field(default=None, max_length=500)
    text: str = Field(min_length=1, max_length=100_000)
    detailed_description: str | None = Field(default=None, max_length=20_000)
    chapter_or_section: str | None = Field(default=None, max_length=240)
    page_number: int | None = Field(default=None, ge=1)
    language: str | None = Field(default=None, max_length=32)
    verification_status: Literal["DRAFT", "NEEDS_REVIEW", "VERIFIED"] = "DRAFT"


class LibraryArticleUpdate(LibraryArticleInput):
    pass


class LibraryArticleResponse(LibraryArticleInput):
    id: uuid.UUID
    document_id: uuid.UUID
    is_archived: bool
    sort_order: int
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class LibraryDocumentUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    instrument_number: str | None = Field(default=None, max_length=160)
    year: int | None = Field(default=None, ge=1800, le=2200)
    document_type: Literal["LAW", "REGULATION", "ORDER", "DECREE", "OTHER"] = "OTHER"
    enacted_date: date | None = None
    publication_date: date | None = None
    effective_date: date | None = None
    gazette_reference: str | None = Field(default=None, max_length=240)
    issuing_authority: str | None = Field(default=None, max_length=240)
    language: str | None = Field(default=None, max_length=32)
    legal_domain: str | None = Field(default=None, max_length=160)
    legal_status: Literal["IN_FORCE", "NOT_IN_FORCE", "AMENDED", "REPEALED", "SUPERSEDED", "UNKNOWN"] = "UNKNOWN"
    source_url: HttpUrl | None = None
    source_website: str | None = Field(default=None, max_length=255)
    collection_category: str | None = Field(default=None, max_length=80)
    available_languages: list[str] = Field(default_factory=list, max_length=8)
    english_text: str | None = Field(default=None, max_length=2_000_000)
    english_text_status: Literal["AVAILABLE", "NOT_AVAILABLE", "REVIEW_REQUIRED", "UNKNOWN"] = "REVIEW_REQUIRED"
    import_status: Literal["PENDING_REVIEW", "PUBLISHED"] = "PENDING_REVIEW"


class LibraryDocumentResponse(BaseModel):
    id: uuid.UUID
    title: str
    suggested_title: str | None = None
    instrument_number: str | None
    year: int | None
    document_type: str
    enacted_date: date | None
    publication_date: date | None
    effective_date: date | None
    gazette_reference: str | None
    issuing_authority: str | None
    language: str | None
    legal_domain: str | None
    legal_status: str
    source_url: str | None
    source_website: str | None = None
    collection_category: str | None = None
    available_languages: list[str] = Field(default_factory=list)
    english_text: str | None = None
    english_text_status: str = "REVIEW_REQUIRED"
    original_filename: str
    size_bytes: int
    extraction_status: str
    extraction_method: str | None
    extraction_error: str | None
    import_status: str
    is_archived: bool
    previous_version_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    article_count: int = 0
    articles: list[LibraryArticleResponse] = Field(default_factory=list)
    model_config = ConfigDict(from_attributes=True)


class LibraryRelatedDocumentResponse(BaseModel):
    id: uuid.UUID
    title: str
    instrument_number: str | None
    year: int | None
    language: str | None
    legal_status: str
    import_status: str
    is_archived: bool
    relation_type: str


class LibraryRelationInput(BaseModel):
    related_document_id: uuid.UUID
    relation_type: Literal["AMENDS", "REPEALS", "REPLACES", "IMPLEMENTS", "CONSOLIDATES", "RELATED_TO", "LANGUAGE_VERSION"]


class LibrarySearchResult(BaseModel):
    result_type: Literal["DOCUMENT", "ARTICLE"]
    document: LibraryDocumentResponse
    article: LibraryArticleResponse | None = None
    excerpt: str
    exact_reference_match: bool = False


class LibrarySearchResponse(BaseModel):
    results: list[LibrarySearchResult]
    applicability_counts: dict[str, int]


class LibraryImportItemResponse(BaseModel):
    id: uuid.UUID
    filename: str
    status: str
    message: str | None
    document_id: uuid.UUID | None
    source_url: str | None = None
    sha256: str | None = None
    source_metadata: dict = Field(default_factory=dict)
    model_config = ConfigDict(from_attributes=True)


class LibraryImportResponse(BaseModel):
    id: uuid.UUID
    filename: str
    import_type: str
    status: str
    summary: dict
    created_at: datetime
    items: list[LibraryImportItemResponse] = Field(default_factory=list)
