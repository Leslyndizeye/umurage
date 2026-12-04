import io
import zipfile

from app.cases.document_extraction import DOCX_MIME, extract_document, is_valid_docx


def _simple_text_pdf(text: str) -> bytes:
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, body in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode("ascii") + body + b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF".encode("ascii"))
    return bytes(output)


def _simple_docx(text: str) -> bytes:
    content = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
    <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>'''
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", content)
    return output.getvalue()


def test_plain_text_pdf_and_docx_are_extracted_locally():
    text = "A fictional tax appeal concerns the timing of a customs valuation adjustment."
    plain = extract_document(text.encode(), "text/plain")
    pdf = extract_document(_simple_text_pdf(text), "application/pdf")
    docx_bytes = _simple_docx(text)
    docx = extract_document(docx_bytes, DOCX_MIME)

    assert plain.status == "COMPLETED" and plain.text == text
    assert pdf.status == "COMPLETED" and "customs valuation" in pdf.text
    assert docx.status == "COMPLETED" and "tax appeal" in docx.text
    assert plain.method == "plain_text"
    assert pdf.method == "pdf_text"
    assert docx.method == "docx_text"
    assert is_valid_docx(docx_bytes)
    assert not is_valid_docx(b"not a Word document")


def test_scanned_pdf_is_never_marked_searchable_without_ocr():
    from shutil import which

    if which("tesseract"):
        return
    result = extract_document(_simple_text_pdf(""), "application/pdf")
    assert result.status == "FAILED"
    assert result.text is None
    assert "Tesseract OCR" in (result.error or "")


def test_extracted_text_is_bounded_and_unsupported_files_fail_closed():
    large = extract_document(("A " * 300_000).encode(), "text/plain")
    unsupported = extract_document(b"SAMPLE", "application/octet-stream")
    assert large.status == "COMPLETED"
    assert len(large.text or "") <= 500_000
    assert unsupported.status == "FAILED"
    assert unsupported.text is None
