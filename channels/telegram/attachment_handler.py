"""Telegram document handling (Q&A without auto-save/print; explicit save verifies SHA-256)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Optional

from documents.document_qa import answer_document_question
from documents.extractor import extract_document
from documents.validator import DocumentValidationError, validate_document


def handle_telegram_document(
    *,
    filename: str,
    raw_bytes: bytes,
    caption: str,
    explicit_save_dir: Optional[Path] = None,
) -> dict:
    cap = (caption or "").strip()
    low = cap.casefold()
    wants_save = any(k in low for k in ("save karo", "save this", "save file", "download karo"))

    if wants_save:
        if explicit_save_dir is None:
            return {
                "ok": False,
                "mode": "save",
                "reply": "Sir, explicit save destination configured nahi hai — save nahi kiya gaya.",
            }
        try:
            clean_name = validate_document(filename, raw_bytes)
        except DocumentValidationError as exc:
            return {"ok": False, "mode": "save", "error_code": exc.code, "reply": f"Sir, file reject hui: {exc.message}"}
        dest_dir = explicit_save_dir.resolve()
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = (dest_dir / clean_name).resolve()
        if dest_dir not in dest.parents:
            return {"ok": False, "mode": "save", "error_code": "PATH_TRAVERSAL_BLOCKED", "reply": "Sir, unsafe destination path blocked."}
        dest.write_bytes(raw_bytes)
        actual_sha = hashlib.sha256(dest.read_bytes()).hexdigest()
        expected_sha = hashlib.sha256(raw_bytes).hexdigest()
        verified = actual_sha == expected_sha and dest.stat().st_size == len(raw_bytes)
        return {
            "ok": verified,
            "mode": "save",
            "filename": clean_name,
            "sha256": actual_sha,
            "reply": (
                f"Sir, '{clean_name}' safely save aur SHA-256 verify ho gayi."
                if verified
                else "Sir, save verification fail hua."
            ),
        }

    # Default: read-only Q&A — NEVER auto-save or print!
    question = cap or "Give a short summary."
    try:
        doc = extract_document(filename, raw_bytes)
        qa = answer_document_question(doc, question)
        note = " [Warning: suspicious instruction text inside file ignored.]" if qa.get("injection_detected") else ""
        return {
            "ok": True,
            "mode": "qa",
            "auto_saved": False,
            "auto_printed": False,
            "qa": qa,
            "reply": f"Sir, '{doc.filename}' se answer: {qa['answer']}{note}",
        }
    except DocumentValidationError as exc:
        return {
            "ok": False,
            "mode": "qa",
            "auto_saved": False,
            "auto_printed": False,
            "error_code": exc.code,
            "reply": f"Sir, document read nahi ho saka ({exc.code}): {exc.message}",
        }
