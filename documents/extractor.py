"""Unified safe document extractor (lazy-loads optional pypdf/docx/openpyxl; zero local AI/OCR).

v0.5.1 improvements:
- Preserves Markdown/section headings alongside every extracted section.
- Groups plain-text/Markdown paragraphs cleanly instead of fragmenting every line.
- Extracts DOCX tables (with table/row refs) in addition to paragraphs.
- Extracts XLSX row-level refs (`sheet-<name>:row-<n>`) for precise citation.
- Extracts JSON top-level keys as separate addressable sections (`json:<key>`).
"""

from __future__ import annotations

import io
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from documents.document_policy import MAX_EXTRACTED_CHARS
from documents.text_reader import read_csv_text, read_json_text, read_plain_text
from documents.validator import DocumentValidationError, validate_document

_HEADING_RE = re.compile(r"^\s*(#{1,6})\s+(.+?)\s*$")


@dataclass
class ExtractedDocument:
    filename: str
    extension: str
    size_bytes: int
    text: str
    sections: list[dict[str, str]] = field(default_factory=list)
    parser: str = ""
    truncated: bool = False
    doc_id: str = ""


def _split_paragraphs_with_headings(text: str) -> list[dict[str, str]]:
    """Split TXT/MD into heading-tagged paragraph sections preserving exact order."""
    sections: list[dict[str, str]] = []
    current_heading = ""
    buf: list[str] = []
    para_idx = 0

    def _flush() -> None:
        nonlocal para_idx
        if not buf:
            return
        para_idx += 1
        body = "\n".join(buf).strip()
        if body:
            sec: dict[str, str] = {"ref": f"para-{para_idx}", "text": body}
            if current_heading:
                sec["heading"] = current_heading
            sections.append(sec)
        buf.clear()

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            _flush()
            continue
        m = _HEADING_RE.match(line)
        if m:
            _flush()
            current_heading = m.group(2).strip()
            para_idx += 1
            sections.append({"ref": f"heading-{para_idx}", "heading": current_heading, "text": current_heading})
            continue
        buf.append(line)
    _flush()
    return sections


def extract_document(filename: str, raw_bytes: bytes, *, source_path: str = "", doc_id: str = "") -> ExtractedDocument:
    """Validate and extract real text bytes from supported documents."""
    clean_name = validate_document(filename, raw_bytes, source_path=source_path)
    ext = Path(clean_name).suffix.lower()
    sections: list[dict[str, str]] = []
    parser_name = ""

    try:
        if ext in {".txt", ".md"}:
            text = read_plain_text(raw_bytes)
            parser_name = "builtin_utf8"
            sections = _split_paragraphs_with_headings(text)
        elif ext == ".csv":
            text = read_csv_text(raw_bytes)
            parser_name = "builtin_csv"
            for idx, line in enumerate(text.splitlines()):
                if line.strip():
                    sections.append({"ref": f"row-{idx + 1}", "text": line})
        elif ext == ".json":
            text = read_json_text(raw_bytes)
            parser_name = "builtin_json"
            try:
                parsed: Any = json.loads(raw_bytes.decode("utf-8"))
                if isinstance(parsed, dict):
                    for k, v in list(parsed.items())[:100]:
                        sections.append({"ref": f"json:{k}", "heading": str(k), "text": f"{k}: {json.dumps(v, ensure_ascii=False)[:800]}"})
                elif isinstance(parsed, list):
                    for idx, item in enumerate(parsed[:100], start=1):
                        sections.append({"ref": f"json[{idx - 1}]", "text": json.dumps(item, ensure_ascii=False)[:800]})
                else:
                    sections.append({"ref": "json", "text": text[:2000]})
            except Exception:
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
                    for s_idx, sec in enumerate(_split_paragraphs_with_headings(pt), start=1):
                        sec_out = dict(sec)
                        sec_out["ref"] = f"page-{p_idx}:p-{s_idx}"
                        sections.append(sec_out)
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
            parts: list[str] = []
            current_heading = ""
            p_num = 0
            for p in doc.paragraphs:
                pt = p.text.strip()
                if not pt:
                    continue
                p_num += 1
                style_name = (getattr(p.style, "name", "") or "").lower()
                if "heading" in style_name or "title" in style_name:
                    current_heading = pt
                sec: dict[str, str] = {"ref": f"para-{p_num}", "text": pt}
                if current_heading:
                    sec["heading"] = current_heading
                sections.append(sec)
                parts.append(pt)
            for t_idx, tbl in enumerate(doc.tables, start=1):
                for r_idx, row in enumerate(tbl.rows, start=1):
                    vals = [c.text.strip() for c in row.cells if c.text.strip()]
                    if vals:
                        line = " | ".join(vals)
                        parts.append(line)
                        sec_t: dict[str, str] = {"ref": f"table-{t_idx}:row-{r_idx}", "text": line}
                        if current_heading:
                            sec_t["heading"] = current_heading
                        sections.append(sec_t)
            text = "\n".join(parts)[:MAX_EXTRACTED_CHARS]
            parser_name = "python-docx"
        elif ext == ".xlsx":
            from openpyxl import load_workbook

            wb = load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
            parts = []
            for sname in wb.sheetnames:
                ws = wb[sname]
                rows_txt = []
                header_row: list[str] = []
                for r_idx, row in enumerate(ws.iter_rows(max_row=200, values_only=True), start=1):
                    vals = ["" if v is None else str(v).strip() for v in row]
                    if not any(vals):
                        continue
                    if not header_row and r_idx == 1:
                        header_row = vals
                        line = " | ".join(v for v in vals if v)
                    elif header_row and len(header_row) >= len(vals):
                        pairs = [f"{header_row[i] or f'col{i+1}'}={vals[i]}" for i in range(len(vals)) if vals[i]]
                        line = "; ".join(pairs)
                    else:
                        line = " | ".join(v for v in vals if v)
                    rows_txt.append(line)
                    sections.append({"ref": f"sheet-{sname}:row-{r_idx}", "heading": sname, "text": line[:600]})
                if rows_txt:
                    parts.append(f"[{sname}]\n" + "\n".join(rows_txt))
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
        sections=sections[:300],
        parser=parser_name,
        truncated=(len(text) >= MAX_EXTRACTED_CHARS),
        doc_id=(doc_id or clean_name),
    )
