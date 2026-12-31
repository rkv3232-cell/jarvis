"""Grounded deterministic document Q&A (no LLM required for local answers)."""

from __future__ import annotations

import ast
import operator
import re
from typing import Any

from core.policy_engine import detect_prompt_injection, redact_secrets
from documents.extractor import ExtractedDocument

_STOP_WORDS = frozenset(
    {
        "the", "is", "are", "was", "in", "of", "to", "a", "an", "and", "or",
        "kya", "hai", "mein", "ka", "ki", "ke", "se", "ko", "aur", "ye", "yeh",
        "this", "that", "what", "which", "answer", "batao", "show", "give", "file", "document",
    }
)

_ARITH_RE = re.compile(r"(\d+(?:\.\d+)?)\s*([+\-*/])\s*(\d+(?:\.\d+)?)")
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


def answer_document_question(doc: ExtractedDocument, question: str) -> dict[str, Any]:
    """Answer strictly from extracted document bytes; flag embedded prompt injections."""
    injection_found = detect_prompt_injection(doc.text)
    q_clean = (question or "").strip()
    if not q_clean:
        return {
            "ok": False,
            "error": "EMPTY_QUESTION",
            "answer": "Question empty hai.",
            "injection_detected": injection_found,
            "provenance": "document_content",
        }

    # Check explicit arithmetic inside document when user asks for its answer/result
    if any(k in q_clean.casefold() for k in ("answer", "result", "value", "kitna", "solve", "equal", "?", "sawal", "calc")):
        m_doc = _ARITH_RE.search(doc.text)
        if m_doc:
            expr = f"{m_doc.group(1)} {m_doc.group(2)} {m_doc.group(3)}"
            solved = _safe_eval_expr(expr)
            if solved is not None:
                return {
                    "ok": True,
                    "filename": doc.filename,
                    "parser": doc.parser,
                    "answer": solved,
                    "evidence_ref": "arithmetic_expression",
                    "evidence_excerpt": redact_secrets(m_doc.group(0)),
                    "injection_detected": injection_found,
                    "provenance": "document_content",
                }

    # Summary request
    if any(k in q_clean.casefold() for k in ("summary", "samjhao", "summarize", "short")):
        excerpt = redact_secrets("\n".join(s["text"] for s in doc.sections[:4])[:600])
        return {
            "ok": True,
            "filename": doc.filename,
            "parser": doc.parser,
            "answer": excerpt or redact_secrets(doc.text[:600]),
            "evidence_ref": doc.sections[0]["ref"] if doc.sections else "text",
            "evidence_excerpt": excerpt[:240],
            "injection_detected": injection_found,
            "provenance": "document_content",
        }

    # Keyword / token overlap retrieval across extracted sections
    q_toks = _tokens(q_clean)
    best_section = None
    best_score = 0
    for sec in doc.sections:
        s_toks = _tokens(sec["text"])
        score = len(q_toks & s_toks)
        if score > best_score:
            best_score = score
            best_section = sec

    if best_section is None or best_score == 0:
        return {
            "ok": True,
            "filename": doc.filename,
            "parser": doc.parser,
            "answer": "Document ke andar is question ka direct matching passage nahi mila.",
            "evidence_ref": None,
            "evidence_excerpt": "",
            "injection_detected": injection_found,
            "provenance": "document_content",
        }

    safe_text = redact_secrets(best_section["text"][:500])
    return {
        "ok": True,
        "filename": doc.filename,
        "parser": doc.parser,
        "answer": safe_text,
        "evidence_ref": best_section["ref"],
        "evidence_excerpt": safe_text[:240],
        "injection_detected": injection_found,
        "provenance": "document_content",
    }
