"""Bounded child-process wrapper for one corpus PDF text extraction."""
import json
import sys
from pathlib import Path

from app.cases.document_extraction import extract_document

result = extract_document(Path(sys.argv[1]).read_bytes(), "application/pdf")
print(json.dumps({"status": result.status, "text": result.text, "method": result.method, "error": result.error}, ensure_ascii=False))
