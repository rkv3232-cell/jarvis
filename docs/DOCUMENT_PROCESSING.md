# Document Processing & Q&A (`documents/`, v0.3.0)

> Fixes historical **UI-ATTACH** and **TG-DOC-01** gaps with real byte extraction and zero local AI/OCR models.

## Supported Formats
- **First-class (stdlib only):** `.txt`, `.md`, `.csv`, `.json`
- **Lightweight embedded-text parsers (lazy-loaded):** `.pdf` (`pypdf`), `.docx` (`python-docx`), `.xlsx` (`openpyxl`)
- **Explicitly blocked:** Encrypted PDFs, scanned/image-only PDFs (no local OCR in v1.0), executables/unknown formats, macro-enabled archives (`vbaProject.bin`), zip-bombs (`> 20 MB` uncompressed or `> 50x` ratio), path traversal (`..`), protected paths (Aadhaar UCL, `.env`).

## Limits
- Max upload size: **`5 MB`** (memory-safe for 8 GB Laptop).
- Max extracted text: **`200,000` chars**.

## Grounded Deterministic Q&A
- Reads real file bytes (never metadata-only).
- Supports marker/keyword section retrieval, short summaries, and safe AST arithmetic (`"7 + 4 = ?"` → `"11"`).
- Flags embedded prompt-injection text (`injection_detected: true`) and never executes document instructions.
- Telegram caption default = read-only Q&A (**no auto-save or print**). Explicit save verifies SHA-256 digest.
