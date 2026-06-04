"""Central configuration, loaded from environment / .env."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# backend/ directory
BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def _find_skills_dir() -> Path:
    """Locate the agentic-commerce-skills `skills/` dir.

    Works whether this app sits beside the repo (sibling layout) or inside it
    (examples/shopping-agent/...). Honour SKILLS_DIR if set.
    """
    env = os.getenv("SKILLS_DIR")
    if env:
        return Path(env)
    for parent in [BASE_DIR, *BASE_DIR.parents]:
        # in-repo layout: .../agentic-commerce-skills/skills
        direct = parent / "skills"
        if direct.exists() and any(direct.rglob("SKILL.md")):
            return direct
        # sibling layout: .../<root>/agentic-commerce-skills/skills
        nested = parent / "agentic-commerce-skills" / "skills"
        if nested.exists():
            return nested
    return BASE_DIR / "skills"


class Settings:
    # --- LLM (BigModel / 智谱 GLM, OpenAI-compatible endpoint) ---
    bigmodel_api_key: str = os.getenv("BIGMODEL_API_KEY", "")
    bigmodel_base_url: str = os.getenv(
        "BIGMODEL_BASE_URL", "https://open.bigmodel.cn/api/paas/v4"
    )
    bigmodel_model: str = os.getenv("BIGMODEL_MODEL", "glm-4.6")

    # --- Server / merchant wiring ---
    port: int = int(os.getenv("PORT", "8000"))
    merchant_base_url: str = os.getenv(
        "MERCHANT_BASE_URL", "http://127.0.0.1:8000/ucp/v1"
    )
    platform_ucp_profile: str = os.getenv(
        "PLATFORM_UCP_PROFILE", "https://platform.example/.well-known/ucp"
    )

    # --- Skills location ---
    skills_dir: Path = _find_skills_dir()


settings = Settings()
