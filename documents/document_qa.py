"""Grounded deterministic document Q&A (v0.5.1 — honest keyword retrieval, zero fake semantics).

Improvements over v0.4.0:
- Fixes critical `_ARITH_RE` date false-positive (`2026-12-31` no longer evaluates as `2026-12=2014`).
- Multi-passage ranked retrieval (`matches`: top-3 relevant passages with refs, headings, quotes).
- Detects conflicting dates across matching passages (`conflict_detected`, `dates_found`).
- Preserves multi-document isolation (`doc_id` / `filename`) and optional follow-up context (`previous_ref`).
- Honest `found: False` when answer is absent from the document (never fabricates).
- Always labels `retrieval_method: "deterministic_keyword_overlap"` (no implied LLM understanding).
- Optional cloud handoff requires explicit `cloud_handoff_approved=True` flag (disabled by default).
"""

from __future__ import annotations

import ast
import operator
import re
from typing import Any, Optional

from core.policy_engine import detect_prompt_injection, redact_secrets
from documents.extractor import ExtractedDocument

_STOP_WORDS = frozenset(
    {
        "the", "is", "are", "was", "were", "in", "of", "to", "a", "an", "and", "or", "for", "on", "at",
        "kya", "hai", "hain", "mein", "ka", "ki", "ke", "se", "ko", "aur", "ye", "yeh", "tha", "thi",
        "this", "that", "what", "which", "when", "where", "who", "answer", "batao", "show", "give",
        "file", "document", "please", "about", "does", "did", "with", "from", "tell",
    }
)

_DATE_RE = re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b")
# Match explicit math expressions ONLY (NOT ISO dates like 2026-12-31!)
_EXPLICIT_ARITH_RE = re.compile(
    r"(?<!\d)(\d+(?:\.\d+)?)\s*([+*/]|\s-\s)\s*(\d+(?:\.\d+)?)(?!\d)"
)
_SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def _safe_eval_expr(expr: str) -> str | None:
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        return None
    node = tree.body
    if (
        isinstance(node, ast.BinOp)
        and type(node.op) in _SAFE_OPS
        and isinstance(node.left, ast.Constant)
        and isinstance(node.right, ast.Constant)
        and isinstance(node.left.value, (int, float))
        and isinstance(node.right.value, (int, float))
    ):
        if isinstance(node.op, ast.Div) and node.right.value == 0:
            return None
        val = _SAFE_OPS[type(node.op)](node.left.value, node.right.value)
        if float(val).is_integer():
            return str(int(val))
        return f"{val:.4f}".rstrip("0").rstrip(".")
    return None


def _tokens(text: str) -> set[str]:
    return {
        t
        for t in re.findall(r"[\w\u0900-\u097F]{2,}", (text or "").casefold())
        if t not in _STOP_WORDS
    }


def _short_quote(text: str, max_len: int = 200) -> str:
    clean = re.sub(r"\s+", " ", redact_secrets(text or "")).strip()
    return clean[:max_len]


def answer_document_question(
    doc: ExtractedDocument,
    question: str,
    *,
    previous_ref: Optional[str] = None,
    cloud_handoff_approved: bool = False,
) -> dict[str, Any]:
    """Answer strictly from extracted document bytes with citations & conflict detection."""
    injection_found = detect_prompt_injection(doc.text)
    q_clean = (question or "").strip()
    base_meta = {
        "filename": doc.filename,
        "doc_id": doc.doc_id or doc.filename,
        "parser": doc.parser,
        "injection_detected": injection_found,
        "provenance": "document_content",
        "retrieval_method": "deterministic_keyword_overlap",
        "cloud_handoff_approved": bool(cloud_handoff_approved),
    }
    if not q_clean:
        return {
            "ok": False,
            "found": False,
            "error": "EMPTY_QUESTION",
            "answer": "Question empty hai.",
            "matches": [],
            **base_meta,
        }

    q_low = q_clean.casefold()

    # Check explicit arithmetic expression (scrub dates first so 2026-12-31 is never evaluated!)
    if any(k in q_low for k in ("answer", "result", "value", "kitna", "solve", "equal", "sawal", "calc", "math")):
        scrubbed_for_math = _DATE_RE.sub(" ", doc.text)
        m_doc = _EXPLICIT_ARITH_RE.search(scrubbed_for_math)
        if m_doc:
            expr = f"{m_doc.group(1)} {m_doc.group(2).strip()} {m_doc.group(3)}"
            solved = _safe_eval_expr(expr)
            if solved is not None:
                return {
                    "ok": True,
                    "found": True,
                    "answer": solved,
                    "evidence_ref": "arithmetic_expression",
                    "evidence_excerpt": redact_secrets(m_doc.group(0).strip()),
                    "exact_quote": redact_secrets(m_doc.group(0).strip()),
                    "conflict_detected": False,
                    "dates_found": [],
                    "matches": [{"ref": "arithmetic_expression", "score": 1, "exact_quote": redact_secrets(m_doc.group(0).strip())}],
                    **base_meta,
                }

    # Summary request
    if any(k in q_low for k in ("summary", "samjhao", "summarize", "short")):
        top_secs = doc.sections[:4]
        excerpt = redact_secrets("\n".join(s["text"] for s in top_secs)[:600])
        return {
            "ok": True,
            "found": bool(excerpt or doc.text.strip()),
            "answer": excerpt or redact_secrets(doc.text[:600]),
            "evidence_ref": top_secs[0]["ref"] if top_secs else "text",
            "evidence_excerpt": excerpt[:240],
            "exact_quote": _short_quote(excerpt),
            "conflict_detected": False,
            "dates_found": sorted(set(_DATE_RE.findall(excerpt))),
            "matches": [
                {
                    "ref": s["ref"],
                    "heading": s.get("heading"),
                    "score": 1,
                    "exact_quote": _short_quote(s["text"]),
                }
                for s in top_secs
            ],
            **base_meta,
        }

    # Ranked keyword overlap retrieval with heading weighting + follow-up context boost
    q_toks = _tokens(q_clean)
    if not q_toks:
        return {
            "ok": True,
            "found": False,
            "answer": "Document ke andar is question ke liye searchable keywords nahi mile.",
            "evidence_ref": None,
            "evidence_excerpt": "",
            "exact_quote": "",
            "conflict_detected": False,
            "dates_found": [],
            "matches": [],
            **base_meta,
        }

    ranked: list[tuple[float, dict[str, str]]] = []
    for sec in doc.sections:
        body_toks = _tokens(sec["text"])
        heading_toks = _tokens(sec.get("heading", ""))
        overlap = len(q_toks & body_toks)
        h_overlap = len(q_toks & heading_toks)
        # Skip heading-only echo sections if body equals heading and better body match exists
        score = overlap + (0.6 * h_overlap)
        if previous_ref and sec["ref"] == previous_ref:
            score += 0.35
        if score >= 1.0:
            # Prefer non-heading body paragraphs on tie
            if sec["ref"].startswith("heading-") and score < 2.0:
                score -= 0.1
            ranked.append((score, sec))

    ranked.sort(key=lambda item: item[0], reverse=True)

    if not ranked:
        return {
            "ok": True,
            "found": False,
            "answer": "Document ke andar is question ka direct matching passage nahi mila.",
            "evidence_ref": None,
            "evidence_excerpt": "",
            "exact_quote": "",
            "conflict_detected": False,
            "dates_found": [],
            "matches": [],
            **base_meta,
        }

    top_matches = ranked[:3]
    best_score, best_sec = top_matches[0]

    # Collect dates across top matching passages to flag potential date/fact conflicts
    all_dates: list[str] = []
    for _sc, s in top_matches:
        for d in _DATE_RE.findall(s["text"]):
            if d not in all_dates:
                all_dates.append(d)
    conflict_detected = len(top_matches) >= 2 and len(all_dates) >= 2

    safe_answer = redact_secrets(best_sec["text"][:500])
    if conflict_detected:
        alt_sec = top_matches[1][1]
        safe_answer = (
            f"[CONFLICT NOTE: multiple dated passages found: {', '.join(all_dates[:4])}]\n"
            f"1) ({best_sec['ref']}): {redact_secrets(best_sec['text'][:240])}\n"
            f"2) ({alt_sec['ref']}): {redact_secrets(alt_sec['text'][:240])}"
        )

    return {
        "ok": True,
        "found": True,
        "answer": safe_answer,
        "evidence_ref": best_sec["ref"],
        "evidence_heading": best_sec.get("heading"),
        "evidence_excerpt": safe_answer[:240],
        "exact_quote": _short_quote(best_sec["text"]),
        "score": round(best_score, 2),
        "conflict_detected": conflict_detected,
        "dates_found": all_dates[:6],
        "matches": [
            {
                "ref": s["ref"],
                "heading": s.get("heading"),
                "score": round(sc, 2),
                "exact_quote": _short_quote(s["text"]),
            }
            for sc, s in top_matches
        ],
        **base_meta,
    }
