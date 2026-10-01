from pathlib import Path
import re
from collections import defaultdict
from .safety import WORKSPACE
from .tools import CODE_EXTENSIONS  # we already defined this in tools.py

# Words that are too common to be useful for ranking
STOPWORDS = {
    "the", "and", "for", "with", "this", "that", "from", "your", "have",
    "what", "when", "where", "which", "how", "add", "make", "fix", "update",
    "change", "please", "could", "would", "should", "file", "code", "function"
}


def _extract_keywords(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z_][a-zA-Z0-9_]{2,}", text.lower())
    return {w for w in words if w not in STOPWORDS and not w.isdigit()}


def _score_file(path: Path, keywords: set[str]) -> float:
    """Simple relevance score based on filename + content matches."""
    if not path.is_file():
        return 0.0

    score = 0.0
    name = path.name.lower()
    stem = path.stem.lower()

    # Filename matches are very strong
    for kw in keywords:
        if kw in name or kw in stem:
            score += 8.0
        if kw in str(path).lower():
            score += 2.0

    # Content matches
    try:
        content = path.read_text(encoding="utf-8", errors="ignore")[:12000]
        content_lower = content.lower()
        for kw in keywords:
            count = content_lower.count(kw)
            if count:
                score += min(count, 6) * 1.5
    except Exception:
        pass

    # Prefer source files over others
    if path.suffix.lower() in CODE_EXTENSIONS:
        score += 1.5

    return score


def find_relevant_files(query: str, max_files: int = 6) -> list[Path]:
    """
    Return the most relevant files for a given query.
    """
    keywords = _extract_keywords(query)
    if not keywords:
        return []

    candidates: list[tuple[float, Path]] = []

    for path in WORKSPACE.rglob("*"):
        if not path.is_file():
            continue
        # Skip common noise
        if any(part in path.parts for part in {
            ".git", "node_modules", "__pycache__", ".venv", "venv",
            "dist", "build", ".next", "target", ".code-agent"
        }):
            continue
        if path.suffix.lower() not in CODE_EXTENSIONS and path.suffix.lower() not in {
            ".md", ".toml", ".yaml", ".yml", ".json", ".txt", ".cfg", ".ini"
        }:
            continue

        score = _score_file(path, keywords)
        if score > 2.0:  # threshold
            candidates.append((score, path))

    # Sort by score descending
    candidates.sort(key=lambda x: x[0], reverse=True)
    return [p for _, p in candidates[:max_files]]


def pack_context(query: str, max_files: int = 5, max_chars_per_file: int = 3500) -> str:
    """
    Build a context block containing the most relevant files.
    """
    files = find_relevant_files(query, max_files=max_files)
    if not files:
        return ""

    parts = ["=== Relevant files automatically selected for this request ==="]

    for path in files:
        try:
            rel = path.relative_to(WORKSPACE)
            content = path.read_text(encoding="utf-8", errors="ignore")
            if len(content) > max_chars_per_file:
                content = content[:max_chars_per_file] + "\n\n...[truncated]"
            parts.append(f"\n--- {rel} ---\n{content}")
        except Exception:
            continue

    parts.append("\n=== End of automatic context ===")
    return "\n".join(parts)
