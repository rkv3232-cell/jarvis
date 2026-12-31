"""Lightweight SKILL.md discovery and metadata validator.

Important honesty guarantee: discovering a valid SKILL.md NEVER marks a skill
as executable. Execution requires a verified tool/adapter binding.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

REQUIRED_FRONTMATTER_KEYS = (
    "name",
    "description",
    "permission_level",
    "allowed_tools",
    "requires_approval",
    "privacy_class",
)

REQUIRED_SECTIONS = (
    "Purpose",
    "Activation Conditions",
    "Required Inputs",
    "Allowed Tools",
    "Permission Level",
    "Execution Procedure",
    "Failure Handling",
    "Verification Criteria",
    "Example Commands",
    "Privacy Restrictions",
)

VALID_PERMISSION_LEVELS = frozenset({"L1", "L2", "L3", "L4"})


@dataclass
class SkillReport:
    skill_dir: str
    path: str
    valid: bool
    executable: bool = False  # Always False until bound to a live verified runtime tool.
    name: str = ""
    permission_level: str = ""
    errors: list[str] = field(default_factory=list)


def _split_frontmatter(text: str) -> tuple[dict[str, Any] | None, str, str | None]:
    if not text.startswith("---"):
        return None, text, "Missing starting YAML frontmatter delimiter '---'."
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None, text, "Missing closing YAML frontmatter delimiter '---'."
    try:
        meta = yaml.safe_load(parts[1])
    except yaml.YAMLError as exc:
        return None, parts[2], f"Invalid YAML frontmatter: {exc}"
    if not isinstance(meta, dict):
        return None, parts[2], "YAML frontmatter must be a mapping."
    return meta, parts[2], None


def validate_skill_file(skill_md: Path) -> SkillReport:
    """Validate one SKILL.md file against required metadata and sections."""
    report = SkillReport(
        skill_dir=skill_md.parent.name,
        path=skill_md.as_posix(),
        valid=False,
        executable=False,
    )
    if not skill_md.exists():
        report.errors.append("SKILL.md file not found.")
        return report

    content = skill_md.read_text(encoding="utf-8")
    meta, body, fm_error = _split_frontmatter(content)
    if fm_error or meta is None:
        report.errors.append(fm_error or "Invalid frontmatter.")
        return report

    report.name = str(meta.get("name", "")).strip()
    report.permission_level = str(meta.get("permission_level", "")).strip().upper()

    for key in REQUIRED_FRONTMATTER_KEYS:
        if key not in meta or meta[key] in (None, ""):
            report.errors.append(f"Missing frontmatter key: '{key}'.")

    if report.permission_level and report.permission_level not in VALID_PERMISSION_LEVELS:
        report.errors.append(
            f"Invalid permission_level '{report.permission_level}' (expected L1..L4)."
        )

    if not isinstance(meta.get("allowed_tools"), list):
        report.errors.append("Frontmatter 'allowed_tools' must be a list.")

    for section in REQUIRED_SECTIONS:
        if f"## {section}" not in body:
            report.errors.append(f"Missing required section: '## {section}'.")

    report.valid = len(report.errors) == 0
    return report


def discover_skills(skills_root: Path) -> list[SkillReport]:
    """Discover and validate all `skills/*/SKILL.md` specifications."""
    if not skills_root.exists():
        return []
    reports: list[SkillReport] = []
    for child in sorted(skills_root.iterdir()):
        if child.is_dir():
            candidate = child / "SKILL.md"
            if candidate.exists():
                reports.append(validate_skill_file(candidate))
    return reports
