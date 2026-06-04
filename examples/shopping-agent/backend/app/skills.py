"""Load the UCP Agent Skills (SKILL.md files) from the agentic-commerce-skills repo.

Each skill is a SKILL.md with YAML-ish frontmatter (name, description, metadata).
We parse the frontmatter and keep the markdown body so the agent can be grounded in
the *actual* protocol workflow each skill documents. The agent's tools implement the
REST calls those skills describe; the skill text is injected into the system prompt so
the LLM follows the documented journey (discovery -> identity -> checkout -> payment ->
orders).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .config import settings


@dataclass
class Skill:
    name: str
    stage: str
    description: str
    body: str
    path: Path


_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)


def _parse_frontmatter(text: str) -> tuple[dict, str]:
    m = _FRONTMATTER_RE.match(text)
    if not m:
        return {}, text
    raw, body = m.group(1), m.group(2)
    meta: dict = {}
    key = None
    for line in raw.splitlines():
        if re.match(r"^[A-Za-z_]+:", line):
            key, _, val = line.partition(":")
            key = key.strip()
            meta[key] = val.strip().strip(">").strip()
        elif key and line.strip():
            # folded continuation line (e.g. multi-line description)
            meta[key] = (meta.get(key, "") + " " + line.strip()).strip()
    return meta, body


def _stage_from_path(path: Path) -> str:
    # .../skills/03-checkout/ucp-fulfillment/SKILL.md -> "checkout"
    for part in path.parts:
        m = re.match(r"^\d+-(.+)$", part)
        if m:
            return m.group(1)
    return "general"


def load_skills(skills_dir: Path | None = None) -> list[Skill]:
    skills_dir = skills_dir or settings.skills_dir
    skills: list[Skill] = []
    if not skills_dir.exists():
        return skills
    for skill_md in sorted(skills_dir.rglob("SKILL.md")):
        # skip the accidental "01-discovery 2" duplicate dir if present
        if " 2/" in str(skill_md) or "/01-discovery 2/" in str(skill_md):
            continue
        text = skill_md.read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(text)
        skills.append(
            Skill(
                name=meta.get("name", skill_md.parent.name),
                stage=_stage_from_path(skill_md),
                description=meta.get("description", ""),
                body=body.strip(),
                path=skill_md,
            )
        )
    return skills


def skills_catalog(skills: list[Skill]) -> str:
    """A compact one-line-per-skill catalog for the system prompt."""
    lines = []
    for s in skills:
        desc = " ".join(s.description.split())
        if len(desc) > 240:
            desc = desc[:237] + "..."
        lines.append(f"- **{s.name}** [{s.stage}] — {desc}")
    return "\n".join(lines)
