"""Document filename, extension, traversal, size, and zip-bomb validator."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from documents.document_policy import (
    ALLOWED_EXTENSIONS,
    MAX_DOCUMENT_BYTES,
    MAX_ZIP_EXPANSION_RATIO,
    MAX_ZIP_UNCOMPRESSED_BYTES,
    PROTECTED_DOC_RE,
)


class DocumentValidationError(ValueError):
    """Raised when a document fails safety or format validation."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def validate_document(filename: str, raw_bytes: bytes, *, source_path: str = "") -> str:
    """Validate document safety & return sanitized basename + extension check."""
    raw_name = (filename or "").strip()
    if not raw_name or "\x00" in raw_name:
        raise DocumentValidationError("INVALID_FILENAME", "Invalid document filename.")
    if ".." in raw_name.replace("\\", "/").split("/"):
        raise DocumentValidationError("PATH_TRAVERSAL_BLOCKED", "Path traversal blocked.")
    if PROTECTED_DOC_RE.search(f"{raw_name} {source_path}"):
        raise DocumentValidationError("PROTECTED_PATH_BLOCKED", "Protected resource document access blocked.")

    clean_name = Path(raw_name).name
    ext = Path(clean_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentValidationError(
            "UNSUPPORTED_FORMAT",
            f"Format '{ext or 'none'}' supported nahi hai. Supported: {', '.join(sorted(ALLOWED_EXTENSIONS))}.",
        )

    size = len(raw_bytes or b"")
    if size == 0:
        raise DocumentValidationError("EMPTY_DOCUMENT", "Document empty hai.")
    if size > MAX_DOCUMENT_BYTES:
        raise DocumentValidationError(
            "DOCUMENT_TOO_LARGE",
            f"Document size ({size} B) max limit ({MAX_DOCUMENT_BYTES} B) se bada hai.",
        )

    # Guard ZIP-based Office formats (.docx/.xlsx) against expansion bombs & macros
    if ext in {".docx", ".xlsx"}:
        try:
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                total_uncompressed = 0
                for info in zf.infolist():
                    if info.filename.lower().endswith("vbaproject.bin"):
                        raise DocumentValidationError(
                            "MACRO_BLOCKED",
                            "Macro-enabled content (.bin) safely rejected.",
                        )
                    total_uncompressed += max(0, info.file_size)
                    if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                        raise DocumentValidationError(
                            "ARCHIVE_BOMB_BLOCKED",
                            "Archive uncompressed size safety limit exceed karta hai.",
                        )
                if size > 0 and (total_uncompressed / size) > MAX_ZIP_EXPANSION_RATIO:
                    raise DocumentValidationError(
                        "ARCHIVE_RATIO_BLOCKED",
                        "Suspicious archive compression ratio blocked.",
                    )
        except DocumentValidationError:
            raise
        except zipfile.BadZipFile as exc:
            raise DocumentValidationError("MALFORMED_DOCUMENT", "Corrupt Office archive.") from exc

    return clean_name
