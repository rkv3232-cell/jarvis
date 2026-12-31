"""Document policy guardrails (size, extension, archive expansion, consent)."""

from __future__ import annotations

import re

FIRST_CLASS_EXTENSIONS = frozenset({".txt", ".md", ".csv", ".json"})
OPTIONAL_OFFICE_EXTENSIONS = frozenset({".pdf", ".docx", ".xlsx"})
ALLOWED_EXTENSIONS = FIRST_CLASS_EXTENSIONS | OPTIONAL_OFFICE_EXTENSIONS

MAX_DOCUMENT_BYTES = 5 * 1024 * 1024  # 5 MB bounded limit for limited laptop RAM
MAX_EXTRACTED_CHARS = 200_000
MAX_ZIP_UNCOMPRESSED_BYTES = 20 * 1024 * 1024  # 20 MB cap against zip-bomb abuse
MAX_ZIP_EXPANSION_RATIO = 50.0

PROTECTED_DOC_RE = re.compile(
    r"(?i)(aadhaar\s*ucl|aadhaar\s*sansodhan|uidai|ecmp|eaadhaar|\\.env($|[.\\/])|firebase_sa\.json|\.jarvis_secret|id_rsa)"
)
