"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


DEFAULT_MODELS = {
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-sonnet-latest",
    "gemini": "gemini-2.5-flash",
}


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return int(raw)


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return float(raw)


def _env_optional_float(name: str) -> Optional[float]:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return None
    return float(raw)


@dataclass(frozen=True)
class AgentConfig:
    """Configuration for the Module A PR review agent."""

    enabled: bool
    dry_run: bool
    llm_provider: str
    llm_model: str
    llm_api_key: str
    llm_base_url: Optional[str]
    llm_timeout_seconds: int
    llm_max_tokens: int
    llm_input_cost_per_1m: Optional[float]
    llm_output_cost_per_1m: Optional[float]
    max_comments: int
    min_confidence: float
    max_files_per_run: int
    github_token: str
    github_repository: str
    github_event_path: str
    github_api_url: str

    @classmethod
    def from_env(cls) -> "AgentConfig":
        """Build configuration from environment variables."""
        provider = (os.environ.get("LLM_PROVIDER") or "openai").strip().lower()
        model = (os.environ.get("LLM_MODEL") or "").strip() or DEFAULT_MODELS.get(provider, "")
        base_url = (os.environ.get("LLM_BASE_URL") or "").strip() or None

        api_key = os.environ.get("LLM_API_KEY", "").strip()
        if not api_key:
            key_env_map = {
                "openai": "OPENAI_API_KEY",
                "anthropic": "ANTHROPIC_API_KEY",
                "gemini": "GEMINI_API_KEY",
            }
            env_name = key_env_map.get(provider, "OPENAI_API_KEY")
            api_key = os.environ.get(env_name, "").strip()

        return cls(
            enabled=_env_bool("AGENT_ENABLED", True),
            dry_run=_env_bool("AGENT_DRY_RUN", False),
            llm_provider=provider,
            llm_model=model,
            llm_api_key=api_key,
            llm_base_url=base_url,
            llm_timeout_seconds=_env_int("LLM_TIMEOUT_SECONDS", 60),
            llm_max_tokens=_env_int("LLM_MAX_TOKENS", 4096),
            llm_input_cost_per_1m=_env_optional_float("LLM_INPUT_COST_PER_1M"),
            llm_output_cost_per_1m=_env_optional_float("LLM_OUTPUT_COST_PER_1M"),
            max_comments=_env_int("AGENT_MAX_COMMENTS", 20),
            min_confidence=_env_float("AGENT_MIN_CONFIDENCE", 0.7),
            max_files_per_run=_env_int("AGENT_MAX_FILES", 25),
            github_token=os.environ.get("GITHUB_TOKEN", "").strip(),
            github_repository=os.environ.get("GITHUB_REPOSITORY", "").strip(),
            github_event_path=os.environ.get("GITHUB_EVENT_PATH", "").strip(),
            github_api_url=(os.environ.get("GITHUB_API_URL") or "https://api.github.com").rstrip("/"),
        )
