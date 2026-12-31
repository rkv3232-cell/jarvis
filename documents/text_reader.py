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
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return ""
    header = [c.strip() for c in rows[0]]
    lines = []
    for idx, row in enumerate(rows[1:], start=1):
        pairs = [
            f"{header[i]}={cell.strip()}" if i < len(header) and header[i] else cell.strip()
            for i, cell in enumerate(row)
        ]
        lines.append(f"Row {idx}: " + " | ".join(pairs))
        if sum(len(x) for x in lines) >= MAX_EXTRACTED_CHARS:
            break
    if not lines:
        return " | ".join(header)[:MAX_EXTRACTED_CHARS]
    return "\n".join(lines)[:MAX_EXTRACTED_CHARS]


def read_json_text(raw_bytes: bytes) -> str:
    data = json.loads(raw_bytes.decode("utf-8"))
    return json.dumps(data, indent=2, ensure_ascii=False)[:MAX_EXTRACTED_CHARS]
