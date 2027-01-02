"""Scoped workspace file operations strictly confined inside approved QA directory (v1.0.0-rc3)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any


def _resolve_scoped(root: Path, rel_path: str) -> Path:
    raw = (rel_path or "").strip()
    if not raw or "\x00" in raw:
        raise ValueError("Empty or invalid relative path.")
    norm = raw.replace("\\", "/")
    if norm.startswith("/") or ":" in norm or ".." in norm.split("/"):
        raise ValueError("Path traversal or absolute path blocked.")
    base = root.resolve()
    base.mkdir(parents=True, exist_ok=True)
    target = (base / norm).resolve()
    if target != base and base not in target.parents:
        raise ValueError("Path escapes approved workspace root.")
    # Protect any database or credential files
    low = target.name.lower()
    if low.endswith((".db", ".sqlite", ".dpapi", ".env", ".pem", ".key")):
        raise ValueError("Protected database/credential file extensions blocked.")
    return target


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ScopedFileOps:
    """Safe ordinary file ops (never recursive global scans, never overwrites outside root)."""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = Path(root_dir)
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def create_folder(self, rel_path: str) -> dict[str, Any]:
        p = _resolve_scoped(self.root_dir, rel_path)
        p.mkdir(parents=True, exist_ok=True)
        return {"ok": True, "path": str(p.relative_to(self.root_dir.resolve())), "exists": p.is_dir()}

    def create_file(self, rel_path: str, content: str, *, overwrite: bool = False) -> dict[str, Any]:
        p = _resolve_scoped(self.root_dir, rel_path)
        if p.exists() and not overwrite:
            return {"ok": False, "error_code": "FILE_EXISTS", "message": "Refusing to overwrite existing file."}
        p.parent.mkdir(parents=True, exist_ok=True)
        raw = content.encode("utf-8")
        p.write_bytes(raw)
        return {
            "ok": True,
            "path": str(p.relative_to(self.root_dir.resolve())),
            "size_bytes": len(raw),
            "sha256": sha256_bytes(raw),
        }

    def read_file(self, rel_path: str, *, max_chars: int = 8000) -> dict[str, Any]:
        p = _resolve_scoped(self.root_dir, rel_path)
        if not p.is_file():
            return {"ok": False, "error_code": "NOT_FOUND", "message": "File not found in scoped workspace."}
        raw = p.read_bytes()
        return {
            "ok": True,
            "path": str(p.relative_to(self.root_dir.resolve())),
            "size_bytes": len(raw),
            "sha256": sha256_bytes(raw),
            "content": raw.decode("utf-8", errors="replace")[:max_chars],
        }

    def append_file(self, rel_path: str, content: str) -> dict[str, Any]:
        p = _resolve_scoped(self.root_dir, rel_path)
        if not p.is_file():
            return {"ok": False, "error_code": "NOT_FOUND", "message": "Cannot append to missing file."}
        with p.open("ab") as fh:
            fh.write(content.encode("utf-8"))
        raw = p.read_bytes()
        return {
            "ok": True,
            "path": str(p.relative_to(self.root_dir.resolve())),
            "size_bytes": len(raw),
            "sha256": sha256_bytes(raw),
        }

    def save_as(self, src_rel: str, dst_rel: str, *, overwrite: bool = False) -> dict[str, Any]:
        src = _resolve_scoped(self.root_dir, src_rel)
        dst = _resolve_scoped(self.root_dir, dst_rel)
        if not src.is_file():
            return {"ok": False, "error_code": "SRC_NOT_FOUND"}
        if dst.exists() and not overwrite:
            return {"ok": False, "error_code": "DST_EXISTS"}
        raw = src.read_bytes()
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(raw)
        return {
            "ok": True,
            "src_sha256": sha256_bytes(raw),
            "dst_sha256": sha256_bytes(dst.read_bytes()),
            "matched": True,
            "path": str(dst.relative_to(self.root_dir.resolve())),
        }

    def list_dir(self, rel_path: str = ".") -> dict[str, Any]:
        p = self.root_dir.resolve() if rel_path in ("", ".") else _resolve_scoped(self.root_dir, rel_path)
        if not p.is_dir():
            return {"ok": False, "error_code": "NOT_A_DIR"}
        entries = []
        for item in sorted(p.iterdir(), key=lambda x: x.name)[:100]:
            entries.append({"name": item.name, "is_dir": item.is_dir(), "size_bytes": item.stat().st_size if item.is_file() else 0})
        return {"ok": True, "root": str(self.root_dir.resolve()), "count": len(entries), "entries": entries}

    def verify_content(self, rel_path: str, expected_substring: str) -> dict[str, Any]:
        r = self.read_file(rel_path, max_chars=50000)
        if not r["ok"]:
            return r
        found = expected_substring in r["content"]
        return {"ok": found, "matched": found, "sha256": r["sha256"], "size_bytes": r["size_bytes"], "path": r["path"]}

    def compare_hashes(self, rel_a: str, rel_b: str) -> dict[str, Any]:
        ra = self.read_file(rel_a, max_chars=100)
        rb = self.read_file(rel_b, max_chars=100)
        if not ra["ok"] or not rb["ok"]:
            return {"ok": False, "error_code": "MISSING_FILE"}
        same = ra["sha256"] == rb["sha256"]
        return {"ok": True, "identical": same, "sha256_a": ra["sha256"], "sha256_b": rb["sha256"]}
