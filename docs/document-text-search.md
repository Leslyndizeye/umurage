# Case document text search

UMURAGE keeps uploaded originals in private file storage. The application extracts a bounded plain-text copy for related-case search; it never rewrites the original file or returns extracted passages in the case API. Search only considers documents whose extraction status is `COMPLETED`. `PENDING` and `FAILED` documents are not searched.

PDF text and DOCX XML are parsed locally. DOCX archives are checked against expanded-size and entry-count limits before parsing. The normal backend dependency is the pure-Python `pypdf` parser. Plain text remains supported. Extraction status and a safe error message are visible to authorized case viewers; ADMIN or the responsible Legal Officer can retry an extraction. The extracted text itself is not included in API responses.

## Scanned PDFs and image OCR

OCR is optional. To enable it, install the backend extra with `pip install -e ".[ocr]"`, install the Tesseract OCR executable for the operating system, and make `tesseract` available on `PATH`. The optional extra supplies PDFium rendering and Pillow image handling; Tesseract performs OCR. On Debian or Ubuntu, the system package is `tesseract-ocr`. On Windows, install Tesseract using the official Windows distribution and ensure its install directory is on `PATH`. Restart the backend after installation, then retry extraction from the case record.

English OCR is used by default. To use other installed Tesseract language packs, set `UMURAGE_OCR_LANGUAGES` to a `+`-separated language code list, for example `eng+fra`. The requested language data must be installed with Tesseract. OCR is capped at 10 scanned pages per PDF; image OCR processes one image. Documents that cannot be extracted remain marked `FAILED` with no searchable text. The current local environment does not have Tesseract, so scanned-document OCR is unavailable until that optional system dependency is installed.

Text extraction and ranking are lexical. They provide search evidence, not legal interpretation. Confidentiality checks run before search candidates are retrieved, and matching responses return only general match factors, never document snippets.
