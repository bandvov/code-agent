from pathlib import Path
from typing import Any
from pydantic import BaseModel, Field
import yaml


class AgentConfig(BaseModel):
    model: str = "qwen2.5-coder:14b"
    max_steps: int = 15
    system_prompt_extra: str = ""
    memory_enabled: bool = True
    memory_limit: int = 20
    require_confirmation: list[str] = Field(
        default_factory=lambda: ["write_file", "run_shell", "search_replace", "apply_edits"])
    disabled_tools: list[str] = Field(default_factory=list)
    workspace: str | None = None  # relative path, optional
    auto_test: bool = True
    use_worktree: bool = False  # whether to use git worktree isolation
    embed_model: str = "nomic-embed-text"

def find_config_file(start: Path | None = None) -> Path | None:
    """Walk up from start (or cwd) looking for .code-agent.yaml"""
    current = (start or Path.cwd()).resolve()
    for directory in [current, *current.parents]:
        candidate = directory / ".code-agent.yaml"
        if candidate.is_file():
            return candidate
        # also accept agent.yaml
        candidate = directory / "agent.yaml"
        if candidate.is_file():
            return candidate
    return None


def load_config(start: Path | None = None) -> AgentConfig:
    config_path = find_config_file(start)
    if not config_path:
        return AgentConfig()  # defaults

    with open(config_path, encoding="utf-8") as f:
        data: dict[str, Any] = yaml.safe_load(f) or {}

    return AgentConfig(**data)
