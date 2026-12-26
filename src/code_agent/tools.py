from datetime import datetime
import json
import re
import shutil
import subprocess
from typing import Any
from difflib import unified_diff
from pathlib import Path
import os

from rich.console import Console
from .safety import (
    resolve_safe_path,
    is_dangerous_command,
    split_shell_command,
    is_allowed_executable,
)
from . import safety as safety_module
from .config import AgentConfig
from .memory import (
    add_memory,
    load_memories,
    delete_memory,
)
# ---------- Actual tool functions ----------

console = Console()

_ORIGINAL_WORKSPACE: Path | None = None
_ACTIVE_WORKTREE: Path | None = None
_ACTIVE_BRANCH: str | None = None

# Extensions we consider "source code"
CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java",
    ".c", ".cpp", ".h", ".hpp", ".rb", ".php", ".swift", ".kt",
    ".cs", ".vue", ".svelte"
}

# Files that are usually important
IMPORTANT_NAMES = {
    "main.py", "app.py", "index.js", "index.ts", "main.go", "main.rs",
    "manage.py", "wsgi.py", "asgi.py", "server.js", "app.js",
    "package.json", "pyproject.toml", "requirements.txt", "Cargo.toml",
    "go.mod", "pom.xml", "build.gradle", "Makefile", "Dockerfile",
    "README.md", "readme.md", ".env.example", "tsconfig.json",
    "setup.py", "setup.cfg"
}


def read_file(path: str) -> str:
    p = resolve_safe_path(path)
    if not p.is_file():
        return f"Error: {path} is not a file"
    return p.read_text(encoding="utf-8", errors="replace")


def write_file(path: str, content: str) -> str:
    p = resolve_safe_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"Wrote {len(content)} bytes to {path}"


def list_dir(path: str = ".") -> str:
    p = resolve_safe_path(path)
    if not p.is_dir():
        return f"Error: {path} is not a directory"
    entries = []
    for item in sorted(p.iterdir()):
        kind = "dir" if item.is_dir() else "file"
        entries.append(f"{kind:4} {item.name}")
    return "\n".join(entries) or "(empty)"


def run_shell(command: str) -> str:
    if is_dangerous_command(command) or not is_allowed_executable(command):
        return "Error: Command blocked by safety filter"
    arguments = split_shell_command(command)
    if arguments is None:
        return "Error: Command blocked by safety filter"
    try:
        result = subprocess.run(
            arguments,
            shell=False,
            cwd=safety_module.WORKSPACE,
            capture_output=True,
            text=True,
            timeout=30,
        )
        out = result.stdout
        if result.stderr:
            out += "\nSTDERR:\n" + result.stderr
        if result.returncode != 0:
            out += f"\n[exit code {result.returncode}]"
        return out or "(no output)"
    except subprocess.TimeoutExpired:
        return "Error: Command timed out (30s)"
    except Exception as e:
        return f"Error: {e}"


def search_code(query: str, path: str = ".", file_pattern: str = "*") -> str:
    """
    Search for a string or regex across files.
    Uses ripgrep if available, otherwise falls back to pure Python.
    """
    root = resolve_safe_path(path)
    if not root.exists():
        return f"Error: path {path} does not exist"

    # Try ripgrep first (much faster)
    try:
        cmd = ["rg", "--line-number", "--color", "never",
               "--glob", file_pattern, query, str(root)]
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=30)
        if result.returncode in (0, 1):  # 0 = matches, 1 = no matches
            output = result.stdout.strip()
            return output if output else "No matches found"
        # if rg fails for other reasons, fall through
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    # Pure Python fallback
    matches = []
    pattern = re.compile(query, re.IGNORECASE)
    glob = file_pattern if file_pattern != "*" else "**/*"

    for file_path in root.glob(glob):
        if not file_path.is_file():
            continue
        # skip common binary / large folders
        if any(part in file_path.parts for part in {".git", "node_modules", "__pycache__", ".venv", "dist", "build"}):
            continue
        try:
            text = file_path.read_text(encoding="utf-8", errors="ignore")
            for i, line in enumerate(text.splitlines(), 1):
                if pattern.search(line):
                    rel = file_path.relative_to(safety_module.WORKSPACE)
                    matches.append(f"{rel}:{i}: {line.strip()}")
                    if len(matches) >= 50:  # limit results
                        matches.append("... (truncated)")
                        return "\n".join(matches)
        except Exception:
            continue

    return "\n".join(matches) if matches else "No matches found"


def git_status() -> str:
    return run_shell("git status --short")


def git_diff(staged: bool = False) -> str:
    cmd = "git diff --staged" if staged else "git diff"
    return run_shell(cmd)


def search_replace(
    path: str,
    old_string: str,
    new_string: str,
    replace_all: bool = False,
) -> str:
    """
    Replace exact occurrences of old_string with new_string in a file.
    By default replaces only the first occurrence.
    Set replace_all=True to replace every occurrence.
    """
    p = resolve_safe_path(path)
    if not p.is_file():
        return f"Error: {path} is not a file"

    try:
        content = p.read_text(encoding="utf-8")
    except Exception as e:
        return f"Error reading file: {e}"

    count = content.count(old_string)

    if count == 0:
        # Help the model by showing a short preview of the file
        preview = "\n".join(content.splitlines()[:12])
        return (
            f"Error: old_string not found in {path}.\n"
            f"Make sure the text matches exactly (including whitespace).\n"
            f"File preview (first lines):\n{preview}"
        )

    if count > 1 and not replace_all:
        return (
            f"Error: old_string found {count} times. "
            f"Either make old_string more specific or set replace_all=true."
        )

    if replace_all:
        new_content = content.replace(old_string, new_string)
        replaced = count
    else:
        new_content = content.replace(old_string, new_string, 1)
        replaced = 1

    p.write_text(new_content, encoding="utf-8")
    return f"Successfully replaced {replaced} occurrence(s) in {path}"


def think(thought: str) -> str:
    """
    Scratchpad for reasoning. Does not change any files or run commands.
    Use this to plan before making edits.
    """
    return "Thought recorded."


def remember(content: str) -> str:
    memory = add_memory(content)
    if not memory:
        return "Memory text cannot be empty"
    return f"Remembered: {memory['content']}"


def recall() -> str:
    memories = load_memories()
    if not memories:
        return "No saved memories."
    return "\n".join(
        f"{memory['id']}. {memory['content']}"
        for memory in memories
    )


def forget(reference: str | int) -> str:
    if delete_memory(reference):
        return f"Forgot memory: {reference}"
    return f"Memory '{reference}' not found"


def _preview_replace(content: str, old: str, new: str) -> str:
    """Return a unified diff preview for one replacement."""
    if old not in content:
        return "  (old_string not found)"

    new_content = content.replace(old, new, 1)
    diff = unified_diff(
        content.splitlines(keepends=True),
        new_content.splitlines(keepends=True),
        fromfile="before",
        tofile="after",
        n=3,
    )
    return "".join(diff)


def apply_edits(edits: list[dict], dry_run: bool = True) -> str:
    """
    Apply multiple search/replace edits at once.

    Each edit is a dict: {"path": str, "old_string": str, "new_string": str}

    By default runs in dry_run=True (only shows preview).
    Set dry_run=False to actually write the files.
    """
    if not edits:
        return "No edits provided."

    previews = []
    valid_edits = []

    for i, edit in enumerate(edits, 1):
        path = edit.get("path")
        old = edit.get("old_string")
        new = edit.get("new_string")

        if not all([path, old is not None, new is not None]):
            previews.append(f"[{i}] Invalid edit (missing fields): {edit}")
            continue

        try:
            p = resolve_safe_path(path)
            if not p.is_file():
                previews.append(f"[{i}] {path} — file not found")
                continue

            content = p.read_text(encoding="utf-8")
            count = content.count(old)

            if count == 0:
                previews.append(f"[{i}] {path} — old_string not found")
                continue
            if count > 1:
                previews.append(
                    f"[{i}] {path} — old_string found {count} times (must be unique)"
                )
                continue

            diff_text = _preview_replace(content, old, new)
            previews.append(f"[{i}] {path}\n{diff_text}")
            valid_edits.append((p, content, old, new))

        except Exception as e:
            previews.append(f"[{i}] {path} — error: {e}")

    preview_report = "\n\n".join(previews)

    if not valid_edits:
        return "No valid edits to apply.\n\n" + preview_report

    if dry_run:
        return (
            f"DRY RUN — {len(valid_edits)} edit(s) ready to apply.\n"
            f"Call again with dry_run=false to write the files.\n\n"
            + preview_report
        )

    # Actually apply
    applied = 0
    for p, content, old, new in valid_edits:
        new_content = content.replace(old, new, 1)
        p.write_text(new_content, encoding="utf-8")
        applied += 1

    return f"Successfully applied {applied} edit(s).\n\n" + preview_report


def repo_map(max_depth: int = 3, max_files: int = 80) -> str:
    root = safety_module.WORKSPACE
    important = []
    tree_lines = []
    total_files = 0
    code_files = 0

    def is_ignored(path: Path) -> bool:
        ignored_dirs = {
            ".git", ".svn", "node_modules", "__pycache__", ".venv", "venv",
            "dist", "build", ".next", ".nuxt", "target", "vendor",
            ".mypy_cache", ".ruff_cache", ".pytest_cache", "coverage",
            ".code-agent",   # ← important
        }
        return any(part in ignored_dirs for part in path.parts)

    IMPORTANT_NAMES = {
        "main.py", "app.py", "index.js", "index.ts", "main.go", "main.rs",
        "manage.py", "wsgi.py", "asgi.py", "server.js", "app.js",
        "package.json", "pyproject.toml", "requirements.txt", "Cargo.toml",
        "go.mod", "pom.xml", "build.gradle", "Makefile", "Dockerfile",
        "README.md", "readme.md", ".env.example", "tsconfig.json",
        "setup.py", "setup.cfg", "composer.json",
    }

    for dirpath, dirnames, filenames in os.walk(root):
        current = Path(dirpath)
        dirnames[:] = [d for d in dirnames if not is_ignored(current / d)]

        rel_dir = current.relative_to(root)
        depth = 0 if rel_dir == Path(".") else len(rel_dir.parts)
        if depth > max_depth:
            dirnames.clear()
            continue

        indent = "  " * depth
        tree_lines.append(f"{root.name}/" if depth ==
                          0 else f"{indent}{current.name}/")

        for name in sorted(filenames):
            total_files += 1
            file_path = current / name
            if is_ignored(file_path):
                continue

            if file_path.suffix.lower() in CODE_EXTENSIONS:
                code_files += 1

            # Only real project important files — NOT every .json
            if name in IMPORTANT_NAMES:
                important.append(str(file_path.relative_to(root)))

            if len(tree_lines) < max_files:
                tree_lines.append(f"{indent}  {name}")

    lines = [
        "=== REPO MAP ===",
        f"Root: {root}",
        f"Total files scanned: {total_files}  |  Code files: {code_files}",
        "",
    ]

    if important:
        lines.append("--- Important files ---")
        for f in sorted(set(important))[:30]:
            lines.append(f"  {f}")
        lines.append("")

    lines.append("--- Directory tree (pruned) ---")
    lines.extend(tree_lines[:max_files])
    return "\n".join(lines)

def detect_and_run_tests() -> str:
    """
    Try to detect the project's test runner and execute it.
    Returns the output of the test command.
    """
    command = detect_test_command()
    if command:
        return run_shell(command)
    return "No test suite detected."


def detect_test_command() -> str | None:
    """Detect a project's test command without executing it."""
    root = safety_module.WORKSPACE

    if (root / "manage.py").is_file():
        return "python manage.py test"

    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        try:
            text = pyproject.read_text(encoding="utf-8")
        except OSError:
            text = ""

        if "[tool.pytest.ini_options]" in text or re.search(
            r"pytest(?:[<>=!~]|[\"'\]])", text, re.IGNORECASE
        ):
            return "python -m pytest -q"

    if (root / "pytest.ini").is_file() or (root / "tox.ini").is_file():
        return "python -m pytest -q"

    setup_cfg = root / "setup.cfg"
    if setup_cfg.is_file():
        try:
            setup_text = setup_cfg.read_text(encoding="utf-8")
        except OSError:
            setup_text = ""
        if "[tool:pytest]" in setup_text:
            return "python -m pytest -q"

    if (root / "package.json").is_file():
        try:
            package = json.loads(
                (root / "package.json").read_text(encoding="utf-8")
            )
            scripts = package.get("scripts", {})
            if "test" in scripts:
                return "npm test -- --watchAll=false"
        except (json.JSONDecodeError, OSError):
            pass

    if (root / "Cargo.toml").is_file():
        return "cargo test"
    if (root / "go.mod").is_file():
        return "go test ./..."
    if (root / "Makefile").is_file():
        try:
            makefile = (root / "Makefile").read_text(encoding="utf-8")
        except OSError:
            makefile = ""
        if re.search(r"^test\s*:", makefile, re.MULTILINE):
            return "make test"

    test_dirs = (root / "tests", root / "test")
    has_python_tests = any(
        directory.is_dir()
        and any(
            path.is_file()
            and (
                path.name.startswith("test_")
                or path.name.startswith("test")
                and path.suffix == ".py"
            )
            for path in directory.rglob("*")
        )
        for directory in test_dirs
    )
    if has_python_tests:
        if pyproject.is_file():
            try:
                text = pyproject.read_text(encoding="utf-8")
            except OSError:
                text = ""
            if "pytest" in text.lower():
                return "python -m pytest -q"
        return "python -m unittest discover -q"

    return None


def _validate_branch_name(branch_name: str) -> str | None:
    if not branch_name or len(branch_name) > 200:
        return "Branch name is required and must be 200 characters or fewer."
    if branch_name.startswith("-") or branch_name.startswith("/") or branch_name.endswith("/"):
        return "Invalid branch name."
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/@-]*", branch_name):
        return "Branch name may contain only letters, numbers, '.', '_', '/', '-' and '@'."
    if ".." in branch_name or "//" in branch_name or "@{" in branch_name:
        return "Invalid branch name."
    return None


def _run_git(arguments: list[str], cwd: Path) -> str:
    try:
        result = subprocess.run(
            ["git", *arguments],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        return "Error: git command timed out (30s)"
    except Exception as exc:
        return f"Error: {exc}"

    output = result.stdout
    if result.stderr:
        output += "\n" + result.stderr
    if result.returncode != 0:
        output += f"\n[exit code {result.returncode}]"
    return output.strip() or "(no output)"


def create_worktree(branch_name: str | None = None) -> str:
    """
    Create an isolated git worktree + branch for the agent to work in.
    Returns the path to the new worktree.
    """
    global _ORIGINAL_WORKSPACE, _ACTIVE_WORKTREE, _ACTIVE_BRANCH

    root = safety_module.WORKSPACE

    if _ACTIVE_WORKTREE is not None:
        return f"Error: Worktree already active at {_ACTIVE_WORKTREE}"

    # Must be a git repo
    if not (root / ".git").exists() and not (root / ".git").is_file():
        return "Error: Current directory is not a git repository."

    if branch_name is None:
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        branch_name = f"agent/{timestamp}"
    else:
        branch_error = _validate_branch_name(branch_name)
        if branch_error:
            return f"Error: {branch_error}"
        if _ACTIVE_BRANCH is not None and branch_name != _ACTIVE_BRANCH:
            return f"Error: Active worktree belongs to branch '{_ACTIVE_BRANCH}', not '{branch_name}'"

    worktree_path = root / ".code-agent" / \
        "worktrees" / branch_name.replace("/", "-")

    if worktree_path.exists():
        return f"Error: Worktree already exists at {worktree_path}"

    worktree_path.parent.mkdir(parents=True, exist_ok=True)

    # Create new branch + worktree without shell interpolation.
    result = _run_git(
        ["worktree", "add", "-b", branch_name, str(worktree_path)],
        root,
    )

    if "[exit code" in result or "fatal" in result.lower():
        return f"Failed to create worktree:\n{result}"

    _ORIGINAL_WORKSPACE = root
    _ACTIVE_WORKTREE = worktree_path
    _ACTIVE_BRANCH = branch_name
    safety_module.set_workspace(worktree_path, update_data_workspace=False)

    return (
        f"Created isolated worktree\n"
        f"  Branch : {branch_name}\n"
        f"  Path   : {worktree_path}\n\n"
        f"All subsequent file operations should use this worktree path."
    )


def cleanup_worktree(branch_name: str) -> str:
    """
    Remove a previously created worktree and optionally delete the branch.
    """
    global _ORIGINAL_WORKSPACE, _ACTIVE_WORKTREE, _ACTIVE_BRANCH

    branch_error = _validate_branch_name(branch_name)
    if branch_error:
        return f"Error: {branch_error}"

    worktree_path = _ACTIVE_WORKTREE
    if worktree_path is None:
        worktree_path = (
            safety_module.WORKSPACE / ".code-agent" / "worktrees"
            / branch_name.replace("/", "-")
        )
    original_workspace = _ORIGINAL_WORKSPACE or safety_module.WORKSPACE
    safety_module.set_workspace(original_workspace)

    result1 = _run_git(
        ["worktree", "remove", "--force", str(worktree_path)],
        original_workspace,
    )
    result2 = _run_git(
        ["branch", "-D", branch_name],
        original_workspace,
    )

    # Cleanup folder if it still exists
    if worktree_path.exists():
        shutil.rmtree(worktree_path, ignore_errors=True)

    _ORIGINAL_WORKSPACE = None
    _ACTIVE_WORKTREE = None
    _ACTIVE_BRANCH = None

    return f"Cleanup result:\n{result1}\n{result2}"


def list_worktrees() -> str:
    return _run_git(["worktree", "list"], safety_module.WORKSPACE)


def active_worktree() -> str:
    if _ACTIVE_WORKTREE is None:
        return "No active agent worktree."
    return (
        f"Active worktree:\n"
        f"  Branch : {_ACTIVE_BRANCH}\n"
        f"  Path   : {_ACTIVE_WORKTREE}"
    )


def get_active_branch() -> str | None:
    return _ACTIVE_BRANCH

# ---------- Tool registry ----------


TOOL_FUNCTIONS = {
    "read_file": read_file,
    "write_file": write_file,
    "search_replace": search_replace,
    "list_dir": list_dir,
    "run_shell": run_shell,
    "search_code": search_code,
    "git_status": git_status,
    "git_diff": git_diff,
    "think": think,
    "apply_edits": apply_edits,
    "repo_map": repo_map,
    "run_tests": detect_and_run_tests,
    "create_worktree": create_worktree,
    "cleanup_worktree": cleanup_worktree,
    "list_worktrees": list_worktrees,
    "active_worktree": active_worktree,
    "remember": remember,
    "recall": recall,
    "forget": forget,
}

# OpenAI / Ollama tool schema format
TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the contents of a file",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path to the file"}
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write content to a file (creates parent dirs if needed)",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_dir",
            "description": "List files and directories",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Directory path (default '.')"}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_shell",
            "description": "Run a shell command in the workspace (use carefully)",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string"}
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_code",
            "description": "Search for a string or regex pattern across the codebase. Returns matching lines with file:line.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Text or regex to search for"},
                    "path": {"type": "string", "description": "Directory to search in (default '.')"},
                    "file_pattern": {"type": "string", "description": "Glob pattern, e.g. '*.py' (default '*')"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_status",
            "description": "Show git status (short format)",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_diff",
            "description": "Show git diff. Set staged=true for staged changes only.",
            "parameters": {
                "type": "object",
                "properties": {
                    "staged": {"type": "boolean", "description": "Show staged diff only"}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_replace",
            "description": (
                "Make a precise edit by replacing an exact string in a file. "
                "Prefer this over write_file for existing files. "
                "old_string must match exactly (including indentation and newlines)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative path to the file"
                    },
                    "old_string": {
                        "type": "string",
                        "description": "Exact text to find (must be unique unless replace_all=true)"
                    },
                    "new_string": {
                        "type": "string",
                        "description": "Text that will replace old_string"
                    },
                    "replace_all": {
                        "type": "boolean",
                        "description": "Replace every occurrence (default false)"
                    },
                },
                "required": ["path", "old_string", "new_string"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "think",
            "description": (
                "Use this tool to reason and plan before taking action. "
                "Write your step-by-step plan, what you need to inspect, "
                "and what changes you intend to make. "
                "This tool has no side effects."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "thought": {
                        "type": "string",
                        "description": "Your detailed reasoning and plan"
                    }
                },
                "required": ["thought"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "apply_edits",
            "description": (
                "Propose or apply multiple precise edits at once. "
                "Always call first with dry_run=true to preview the changes. "
                "Each edit must have a unique old_string."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "edits": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "path": {"type": "string"},
                                "old_string": {"type": "string"},
                                "new_string": {"type": "string"},
                            },
                            "required": ["path", "old_string", "new_string"],
                        },
                        "description": "List of search/replace edits"
                    },
                    "dry_run": {
                        "type": "boolean",
                        "description": "If true (default), only show preview without writing"
                    },
                },
                "required": ["edits"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "repo_map",
            "description": (
                "Get a compact overview of the whole repository: "
                "important files, entry points, config files, and a pruned directory tree. "
                "Use this at the beginning of a task or when you need to understand project structure."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "max_depth": {
                        "type": "integer",
                        "description": "How deep to traverse directories (default 3)"
                    },
                    "max_files": {
                        "type": "integer",
                        "description": "Maximum entries in the tree (default 80)"
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_tests",
            "description": (
                "Detect and run the project's test suite "
                "(pytest, npm test, cargo test, go test, etc.). "
                "Use this after making code changes."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_worktree",
            "description": (
                "Create an isolated git worktree + branch for safe experimentation. "
                "Use this before making significant changes if isolation is desired."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "branch_name": {
                        "type": "string",
                        "description": "Optional branch name (default: agent/YYYYMMDD-HHMMSS)"
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cleanup_worktree",
            "description": "Remove a previously created agent worktree and its branch.",
            "parameters": {
                "type": "object",
                "properties": {
                    "branch_name": {"type": "string"}
                },
                "required": ["branch_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_worktrees",
            "description": "List all existing git worktrees.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "active_worktree",
            "description": "Show the currently active agent worktree and branch.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "remember",
            "description": "Save a durable project preference or fact for future sessions.",
            "parameters": {
                "type": "object",
                "properties": {
                    "content": {"type": "string", "description": "Fact or preference to remember"}
                },
                "required": ["content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "recall",
            "description": "List durable project memories saved across sessions.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "forget",
            "description": "Remove a durable project memory by ID or exact text.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reference": {"type": "string", "description": "Memory ID or exact memory text"}
                },
                "required": ["reference"],
            },
        },
    },
]


def execute_tool(name: str, arguments: dict[str, Any], config: AgentConfig) -> str:
    if name in config.disabled_tools:
        return f"Tool '{name}' is disabled in config"

    if name in {"remember", "recall", "forget"} and not config.memory_enabled:
        return "Memory is disabled in config"

    if name == "remember":
        content = arguments.get("content", "")
        memory = add_memory(content, limit=config.memory_limit)
        if not memory:
            return "Memory text cannot be empty"
        return f"Remembered: {memory['content']}"

    # Special case: apply_edits
    if name == "apply_edits":
        dry_run = arguments.get("dry_run", True)
        if dry_run is False:          # only confirm when writing
            console.print(
                "\n[bold yellow]About to apply the following edits:[/bold yellow]")
            # We let the tool itself print the preview, then ask
            # For simplicity we ask before calling:
            answer = console.input(
                "Apply these changes to disk? [y/N] ").strip().lower()
            if not answer.startswith("y"):
                return "User cancelled the edits"
        return apply_edits(**arguments)

    # Normal confirmation for other dangerous tools
    if name in config.require_confirmation:
        console.print(
            f"\n[bold yellow]Tool call requires confirmation:[/bold yellow]")
        console.print(f"  {name}({arguments})")
        answer = console.input("Proceed? [y/N] ").strip().lower()
        if not answer.startswith("y"):
            return "User cancelled the tool call"

    fn = TOOL_FUNCTIONS.get(name)
    if not fn:
        return f"Unknown tool: {name}"

    try:
        return fn(**arguments)
    except TypeError as e:
        return f"Invalid arguments for {name}: {e}"
    except Exception as e:
        return f"Tool error ({name}): {e}"
