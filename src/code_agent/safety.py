from pathlib import Path
import re

# Restrict all file operations to this directory (and below)
WORKSPACE: Path = Path.cwd().resolve()


FORBIDDEN_SHELL = [
    r"\brm\s+-rf\b",
    r"\bsudo\b",
    r"\bmkfs\b",
    r"\bdd\b",
    r">\s*/dev/",
]

def set_workspace(path: Path | str) -> None:
    global WORKSPACE
    WORKSPACE = Path(path).resolve()

def resolve_safe_path(path: str) -> Path:
    """Resolve path and ensure it stays inside WORKSPACE."""
    p = (WORKSPACE / path).resolve()
    try:
        p.relative_to(WORKSPACE)
    except ValueError:
        raise PermissionError(f"Path escapes workspace: {path}")
    return p


def is_dangerous_command(cmd: str) -> bool:
    for pattern in FORBIDDEN_SHELL:
        if re.search(pattern, cmd, re.IGNORECASE):
            return True
    return False
