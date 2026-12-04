from pathlib import Path

import pytest

from scripts.import_legal_corpus import _hash_and_validate_pdf, resolve_pdf


def test_resolve_pdf_uses_unique_normalized_download_filename(tmp_path: Path):
    root = tmp_path / "corpus"
    folder = root / "01_Primary_Tax_Legislation"
    folder.mkdir(parents=True)
    actual = folder / "Law nº 015_2025 of 27_05_2025.pdf"
    actual.write_bytes(b"%PDF-1.7\nbody")

    resolved = resolve_pdf(root, "01_Primary_Tax_Legislation/Law nº 015/2025 of 27/05/2025.pdf")

    assert resolved == actual.resolve()


def test_resolve_pdf_rejects_ambiguous_fallback(tmp_path: Path):
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "Law nº 1.pdf").write_bytes(b"%PDF-1.7")
    (root / "Law no 1.pdf").write_bytes(b"%PDF-1.7")

    with pytest.raises(ValueError, match="more than one"):
        resolve_pdf(root, "Law Nº. 1.pdf")


def test_resolve_pdf_rejects_inventory_path_traversal(tmp_path: Path):
    root = tmp_path / "corpus"
    root.mkdir()

    with pytest.raises(ValueError, match="Unsafe inventory path"):
        resolve_pdf(root, "../outside.pdf")


def test_hash_and_validate_pdf_checks_signature_and_stream_hash(tmp_path: Path):
    valid = tmp_path / "valid.pdf"
    valid.write_bytes(b"%PDF-1.7\nbody")
    size, digest = _hash_and_validate_pdf(valid)
    assert size == valid.stat().st_size
    assert len(digest) == 64

    invalid = tmp_path / "invalid.pdf"
    invalid.write_bytes(b"not a PDF")
    with pytest.raises(ValueError, match="not a PDF"):
        _hash_and_validate_pdf(invalid)
