"""Unified safe document extractor (lazy-loads optional pypdf/docx/openpyxl; zero local AI/OCR)."""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path

from documents.document_policy import MAX_EXTRACTED_CHARS
from documents.text_reader import read_csv_text, read_json_text, read_plain_text
from documents.validator import DocumentValidationError, validate_document


@dataclass
class ExtractedDocument:
    filename: str
    extension: str
    size_bytes: int
    text: str
    sections: list[dict[str, str]] = field(default_factory=list)
    parser: str = ""
    truncated: bool = False


def extract_document(filename: str, raw_bytes: bytes, *, source_path: str = "") -> ExtractedDocument:
    """Validate and extract real text bytes from supported documents."""
    clean_name = validate_document(filename, raw_bytes, source_path=source_path)
    ext = Path(clean_name).suffix.lower()
    sections: list[dict[str, str]] = []
    parser_name = ""

    try:
        if ext in {".txt", ".md"}:
            text = read_plain_text(raw_bytes)
            parser_name = "builtin_utf8"
            for idx, para in enumerate(p.strip() for p in text.splitlines() if p.strip()):
                sections.append({"ref": f"line-{idx + 1}", "text": para})
        elif ext == ".csv":
            text = read_csv_text(raw_bytes)
            parser_name = "builtin_csv"
            for idx, line in enumerate(text.splitlines()):
                sections.append({"ref": f"row-{idx + 1}", "text": line})
        elif ext == ".json":
            text = read_json_text(raw_bytes)
            parser_name = "builtin_json"
            sections.append({"ref": "json", "text": text[:2000]})
        elif ext == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(raw_bytes))
            if reader.is_encrypted:
                raise DocumentValidationError("ENCRYPTED_PDF", "Encrypted PDF supported nahi hai.")
            parts = []
            for p_idx, page in enumerate(reader.pages, start=1):
                pt = (page.extract_text() or "").strip()
                if pt:
                    parts.append(pt)
                    sections.append({"ref": f"page-{p_idx}", "text": pt})
            text = "\n\n".join(parts)[:MAX_EXTRACTED_CHARS]
            parser_name = "pypdf"
            if not text.strip():
                raise DocumentValidationError(
                    "SCANNED_OR_EMPTY_PDF",
                    "PDF mein embedded text nahi mila (local OCR v1.0 mein disabled hai).",
                )
        elif ext == ".docx":
            from docx import Document

            doc = Document(io.BytesIO(raw_bytes))
            parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            text = "\n".join(parts)[:MAX_EXTRACTED_CHARS]
            parser_name = "python-docx"
            for idx, p in enumerate(parts, start=1):
                sections.append({"ref": f"para-{idx}", "text": p})
        elif ext == ".xlsx":
            from openpyxl import load_workbook

            wb = load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
            parts = []
            for sname in wb.sheetnames:
                ws = wb[sname]
                rows_txt = []
                for row in ws.iter_rows(max_row=200, values_only=True):
                    vals = [str(v) for v in row if v is not None]
                    if vals:
                        rows_txt.append(" | ".join(vals))
                if rows_txt:
                    block = "\n".join(rows_txt)
                    parts.append(f"[{sname}]\n{block}")
                    sections.append({"ref": f"sheet-{sname}", "text": block[:2000]})
            wb.close()
            text = "\n\n".join(parts)[:MAX_EXTRACTED_CHARS]
            parser_name = "openpyxl"
        else:
            raise DocumentValidationError("UNSUPPORTED_FORMAT", f"Unsupported format: {ext}")
    except DocumentValidationError:
        raise
    except Exception as exc:
        raise DocumentValidationError("MALFORMED_DOCUMENT", f"File parse fail hua ({type(exc).__name__}).") from exc

    return ExtractedDocument(
        filename=clean_name,
        extension=ext,
        size_bytes=len(raw_bytes),
        text=text,
        sections=sections[:200],
        parser=parser_name,
        truncated=(len(text) >= MAX_EXTRACTED_CHARS),
    )
