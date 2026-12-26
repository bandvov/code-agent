from pathlib import Path
import re

# Restrict all file operations to this directory (and below)
WORKSPACE: Path = Path.cwd().resolve()
DATA_WORKSPACE: Path = WORKSPACE


FORBIDDEN_SHELL = [
    r"(^|[;&|\s])rm(?:\s+[^;&|]*)?\s+-[^\s]*r[^\s]*f\b",
    r"(^|[;&|\s])rm\s+-rf\b",
    r"\bsudo\b",
    r"\bmkfs\b",
    r"\bdd\b",
    r">\s*/dev/",
    r"(^|[;&|\s])rd\s+[/\\]?s\b",
    r"(^|[;&|\s])rmdir\s+[/\\]?s\b",
    r"(^|[;&|\s])del\s+[/\\](?:s|f)\b",
    r"(^|[;&|\s])remove-item\b",
    r"\bformat(?:\.com)?\s+[a-z]:",
    r"\bdiskpart\b",
    r"\bbcdedit\b",
    r"\bshutdown(?:\.exe)?\b",
    r"\breg(?:\.exe)?\s+delete\b",
]

OUTSIDE_REDIRECTION = (
    r"(?:^|[\s])(?:>|>>)\s*(?:"
    r"/(?:[^/\s]|$)|"
    r"[a-zA-Z]:[\\/]|"
    r"\.\.[\\/]"
    r")"
)

def set_workspace(path: Path | str, *, update_data_workspace: bool = True) -> None:
    global WORKSPACE, DATA_WORKSPACE
    WORKSPACE = Path(path).resolve()
    if update_data_workspace:
        DATA_WORKSPACE = WORKSPACE

def resolve_safe_path(path: str) -> Path:
    """Resolve path and ensure it stays inside WORKSPACE."""
    p = (WORKSPACE / path).resolve()
    if not p.is_relative_to(WORKSPACE):
        raise PermissionError(f"Path escapes workspace: {path}")
    return p


def is_dangerous_command(cmd: str) -> bool:
    if not cmd or "\x00" in cmd:
        return True

    if re.search(OUTSIDE_REDIRECTION, cmd, re.IGNORECASE):
        return True

    for pattern in FORBIDDEN_SHELL:
        if re.search(pattern, cmd, re.IGNORECASE):
            return True
    return False
