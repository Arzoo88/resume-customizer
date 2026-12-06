"""Resume text extraction for PDF and DOCX files."""
import io

import pdfplumber
from docx import Document

MAX_FILE_BYTES = 5 * 1024 * 1024
MIN_TEXT_CHARS = 100


class ResumeParseError(ValueError):
    pass


def _parse_pdf(data: bytes) -> str:
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages = [(p.extract_text() or "") for p in pdf.pages]
    except Exception as exc:
        raise ResumeParseError("This PDF could not be read. It may be corrupted or password-protected.") from exc
    return "\n".join(pages)


def _parse_docx(data: bytes) -> str:
    try:
        doc = Document(io.BytesIO(data))
    except Exception as exc:
        raise ResumeParseError("This DOCX could not be read. Re-save it from Word and try again.") from exc
    lines = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                lines.append(" | ".join(cells))
    return "\n".join(lines)


def extract_resume_text(filename: str, data: bytes) -> str:
    name = (filename or "").lower()
    if len(data) == 0:
        raise ResumeParseError("The uploaded file is empty.")
    if len(data) > MAX_FILE_BYTES:
        raise ResumeParseError("File is too large. Maximum size is 5 MB.")
    if name.endswith(".pdf"):
        text = _parse_pdf(data)
    elif name.endswith(".docx"):
        text = _parse_docx(data)
    else:
        raise ResumeParseError("Unsupported file type. Upload a PDF or DOCX file.")
    text = "\n".join(line.rstrip() for line in text.splitlines()).strip()
    if len(text) < MIN_TEXT_CHARS:
        raise ResumeParseError(
            "Not enough text found in the resume. If it is a scanned image, upload a text-based PDF or DOCX."
        )
    return text
