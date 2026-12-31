"""Bounded deterministic readers for TXT, Markdown, CSV, and JSON files."""

from __future__ import annotations

import csv
import io
import json

from documents.document_policy import MAX_EXTRACTED_CHARS


def read_plain_text(raw_bytes: bytes) -> str:
    return raw_bytes.decode("utf-8", errors="replace")[:MAX_EXTRACTED_CHARS]


def read_csv_text(raw_bytes: bytes) -> str:
    text = raw_bytes.decode("utf-8", errors="replace")
    reader = csv.reader(io.StringIO(text))
    lines = []
    for idx, row in enumerate(reader, start=1):
        lines.append(f"Row {idx}: " + " | ".join(cell.strip() for cell in row))
        if sum(len(x) for x in lines) >= MAX_EXTRACTED_CHARS:
            break
    return "\n".join(lines)[:MAX_EXTRACTED_CHARS]


def read_json_text(raw_bytes: bytes) -> str:
    data = json.loads(raw_bytes.decode("utf-8"))
    return json.dumps(data, indent=2, ensure_ascii=False)[:MAX_EXTRACTED_CHARS]
