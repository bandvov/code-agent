from pathlib import Path
import re
import shlex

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
    r"(?i)(?:-enc(?:odedcommand)?|-encodedcommand)\s+[a-z0-9+/=]+",
    r"\$\([^)]*\)",
    r"<\s*",
]

OUTSIDE_REDIRECTION = (
    r"(?:^|[\s])(?:>|>>)\s*(?:"
    r"/(?:[^/\s]|$)|"
    r"[a-zA-Z]:[\\/]|"
    r"\.\.[\\/]"
    r")"
)

ALLOWED_EXECUTABLES = {
    "awk", "cat", "cargo", "cmake",
    "dotnet", "echo", "find", "git", "go", "grep", "head", "less",
    "ls", "make", "mkdir", "mvn", "node", "npm", "npx",
    "pip", "pip3", "pnpm", "pytest", "python", "python3",
    "rg", "rustc", "sed", "tail", "tar", "touch", "unzip",
    "which", "where", "yarn",
}


def split_shell_command(cmd: str) -> list[str] | None:
    if not cmd or "\x00" in cmd:
        return None
    if re.search(r"[;&|`<>]", cmd):
        return None
    try:
        arguments = shlex.split(cmd, posix=True)
    except ValueError:
        return None
    if not arguments:
        return None
    return arguments


def is_allowed_executable(cmd: str) -> bool:
    arguments = split_shell_command(cmd)
    if arguments is None:
        return False
    executable = Path(arguments[0]).name.lower()
    if executable.endswith(".exe"):
        executable = executable[:-4]
    return executable in ALLOWED_EXECUTABLES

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

    if re.search(r"[;&|`]", cmd):
        return True

    if re.search(OUTSIDE_REDIRECTION, cmd, re.IGNORECASE):
        return True

    for pattern in FORBIDDEN_SHELL:
        if re.search(pattern, cmd, re.IGNORECASE):
            return True
    return False
