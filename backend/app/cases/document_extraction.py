"""Bounded, local extraction for private case documents.

The original upload is never rewritten. Only plain extracted text and a safe
status are stored; no extracted text or page snippets are returned by APIs.
"""
from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree


MAX_EXTRACTED_CHARS = 500_000
MAX_PDF_PAGES = 200
MAX_OCR_PAGES = 10
MAX_DOCX_EXPANDED_BYTES = 50 * 1024 * 1024
MAX_DOCX_ENTRIES = 2_000
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@dataclass(frozen=True)
class ExtractionResult:
    status: str
    text: str | None
    method: str | None
    error: str | None


def extract_document(content: bytes, content_type: str) -> ExtractionResult:
    try:
        if content_type == "text/plain":
            text = content.decode("utf-8", errors="replace").strip()
            return _completed(text, "plain_text")
        if content_type == "application/pdf":
            return _extract_pdf(content)
        if content_type == DOCX_MIME:
            return _extract_docx(content)
        if content_type in {"image/jpeg", "image/png"}:
            return _extract_image(content, "jpeg" if content_type == "image/jpeg" else "png")
        return _failed("Text extraction is not available for this document type.")
    except Exception:
        # Avoid returning exception strings that may contain input or filesystem data.
        return _failed("The document could not be read safely. You can retry extraction later.")


def extract_document_path(path: "Path", content_type: str) -> ExtractionResult:
    """Extract a local document without first loading the complete file into RAM."""
    try:
        if content_type == "application/pdf":
            return _extract_pdf(path)
        return _failed("Path-based extraction is available for PDF documents only.")
    except Exception:
        return _failed("The document could not be read safely. You can retry extraction later.")


def is_valid_docx(content: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            entries = archive.infolist()
            return len(entries) <= MAX_DOCX_ENTRIES and sum(item.file_size for item in entries) <= MAX_DOCX_EXPANDED_BYTES and "word/document.xml" in archive.namelist()
    except (OSError, zipfile.BadZipFile, ValueError):
        return False


def _completed(text: str, method: str) -> ExtractionResult:
    cleaned = text[:MAX_EXTRACTED_CHARS].strip()
    if not cleaned:
        return _failed("No searchable text was found in this document.")
    return ExtractionResult("COMPLETED", cleaned, method, None)


def _failed(message: str) -> ExtractionResult:
    return ExtractionResult("FAILED", None, None, message)


def _ocr_available() -> bool:
    return bool(shutil.which("tesseract"))


def _ocr_language() -> str:
    configured = os.getenv("UMURAGE_OCR_LANGUAGES", "eng")
    return configured if re.fullmatch(r"[A-Za-z0-9_+]{1,80}", configured) else "eng"


def _extract_pdf(content: bytes | "Path") -> ExtractionResult:
    from pypdf import PdfReader

    path_source = isinstance(content, Path)
    reader = PdfReader(str(content) if path_source else io.BytesIO(content), strict=False)
    if reader.is_encrypted:
        return _failed("This PDF is password-protected and cannot be indexed.")
    if not 1 <= len(reader.pages) <= MAX_PDF_PAGES:
        return _failed(f"PDFs must contain between 1 and {MAX_PDF_PAGES} pages for indexing.")
    page_text: list[str] = []
    ocr_used = False
    ocr_document = None
    ocr_pages = 0
    try:
        for index, page in enumerate(reader.pages):
            extracted = (page.extract_text() or "").strip()
            if len(extracted) < 32:
                if not _ocr_available():
                    if extracted:
                        page_text.append(extracted)
                    return _failed("Scanned PDF text needs Tesseract OCR. Install Tesseract and the optional OCR package, then retry extraction.")
                try:
                    import pypdfium2 as pdfium
                except ImportError:
                    return _failed("Scanned PDF text needs the optional PDF OCR package. Install the backend OCR extra and retry extraction.")
                if ocr_document is None:
                    ocr_document = pdfium.PdfDocument(str(content) if path_source else content)
                ocr_pages += 1
                if ocr_pages > MAX_OCR_PAGES:
                    return _failed(f"OCR is limited to {MAX_OCR_PAGES} scanned pages per PDF.")
                ocr_page = ocr_document[index]
                bitmap = ocr_page.render(scale=150 / 72)
                image = bitmap.to_pil()
                image.thumbnail((4000, 4000))
                rendered = io.BytesIO()
                image.save(rendered, format="PNG")
                extracted, error = _tesseract(rendered.getvalue())
                if error:
                    return _failed(error)
                ocr_used = True
            if extracted:
                page_text.append(extracted)
            if sum(map(len, page_text)) >= MAX_EXTRACTED_CHARS:
                break
        # Keep page boundaries so downstream legal article extraction can skip
        # tables of contents and preserve page references without changing the PDF.
        return _completed("\n\f\n".join(page_text), "pdf_ocr" if ocr_used else "pdf_text")
    finally:
        if ocr_document is not None:
            ocr_document.close()


def _extract_image(content: bytes, filetype: str) -> ExtractionResult:
    if not _ocr_available():
        return _failed("Image text needs Tesseract OCR. Install Tesseract and retry extraction.")
    try:
        from PIL import Image
    except ImportError:
        return _failed("Image text needs Pillow. Install the backend OCR extra and retry extraction.")
    Image.MAX_IMAGE_PIXELS = 30_000_000
    with Image.open(io.BytesIO(content)) as image:
        image.thumbnail((4000, 4000))
        rendered = io.BytesIO()
        image.save(rendered, format="PNG")
    text, error = _tesseract(rendered.getvalue())
    return _failed(error) if error else _completed(text, "image_ocr")


def _tesseract(image_bytes: bytes) -> tuple[str, str | None]:
    try:
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", _ocr_language()],
            input=image_bytes,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=12,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return "", "OCR exceeded its time limit. Retry with a smaller or clearer document."
    except OSError:
        return "", "Tesseract OCR is unavailable. Install it on the backend host and retry extraction."
    if result.returncode != 0:
        return "", "Tesseract could not read this image. Check its language data and retry extraction."
    return result.stdout.decode("utf-8", errors="replace").strip(), None


def _extract_docx(content: bytes) -> ExtractionResult:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        entries = archive.infolist()
        if len(entries) > MAX_DOCX_ENTRIES or sum(item.file_size for item in entries) > MAX_DOCX_EXPANDED_BYTES:
            return _failed("This Word document exceeds safe extraction limits.")
        if "word/document.xml" not in archive.namelist():
            return _failed("This file is not a valid Word document.")

    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        document_xml = archive.read("word/document.xml")
    upper_xml = document_xml.upper()
    if b"<!DOCTYPE" in upper_xml or b"<!ENTITY" in upper_xml:
        return _failed("This Word document contains unsupported XML declarations.")
    root = ElementTree.fromstring(document_xml)
    text_tag = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"
    paragraph_tag = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"
    text_parts = ["".join(node.text or "" for node in paragraph.iter(text_tag)).strip() for paragraph in root.iter(paragraph_tag)]
    text_parts = [part for part in text_parts if part]
    return _completed("\n".join(text_parts), "docx_text")
