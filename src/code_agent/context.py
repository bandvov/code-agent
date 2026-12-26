from pathlib import Path
import json
import hashlib
import logging
from typing import Optional
import ollama
from . import safety

logger = logging.getLogger(__name__)

# ----------------------------
# Config
# ----------------------------
EMBED_MODEL = "nomic-embed-text"      # good default, pull with: ollama pull nomic-embed-text
MAX_FILES_TO_EMBED = 120              # limit for speed
MAX_CHARS_PER_FILE = 3000


def set_embed_model(model: str) -> None:
    global EMBED_MODEL
    EMBED_MODEL = model.strip() or "nomic-embed-text"


def _cache_dir() -> Path:
    cache_dir = safety.WORKSPACE / ".code-agent" / "embeddings"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir


CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java",
    ".c", ".cpp", ".h", ".hpp", ".rb", ".php", ".swift", ".kt",
    ".cs", ".vue", ".svelte", ".md", ".toml", ".yaml", ".yml",
    ".json", ".txt", ".cfg", ".ini"
}

IGNORE_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv",
    "dist", "build", ".next", "target", ".code-agent",
    ".mypy_cache", ".ruff_cache", ".pytest_cache"
}

# ----------------------------
# Helpers
# ----------------------------

def _should_skip(path: Path) -> bool:
    return any(part in IGNORE_DIRS for part in path.parts)

def _file_hash(path: Path) -> str:
    h = hashlib.md5()
    h.update(str(path).encode())
    h.update(str(path.stat().st_size).encode())
    h.update(str(path.stat().st_mtime_ns).encode())
    try:
        h.update(path.read_bytes()[:MAX_CHARS_PER_FILE])
    except OSError:
        pass
    return h.hexdigest()

def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(x * x for x in b) ** 0.5
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)

def _embed(text: str) -> list[float]:
    """Get embedding from Ollama."""
    text = text.replace("\n", " ").strip()
    if not text:
        return []
    try:
        response = ollama.embeddings(model=EMBED_MODEL, prompt=text[:8000])
        return response["embedding"]
    except Exception as exc:
        logger.warning("Embedding request failed for model %s: %s", EMBED_MODEL, exc)
        return []

def _load_cache(path: Path) -> Optional[dict]:
    cache_file = _cache_dir() / f"{_file_hash(path)}.json"
    if cache_file.exists():
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            if data.get("embed_model") != EMBED_MODEL:
                return None
            if data.get("path") != str(path.relative_to(safety.WORKSPACE)):
                return None
            return data
        except (json.JSONDecodeError, OSError, TypeError, ValueError) as exc:
            logger.warning("Ignoring invalid embedding cache %s: %s", cache_file, exc)
            return None
    return None

def _save_cache(path: Path, embedding: list[float], preview: str) -> None:
    cache_dir = _cache_dir()
    cache_file = cache_dir / f"{_file_hash(path)}.json"
    data = {
        "path": str(path.relative_to(safety.WORKSPACE)),
        "embed_model": EMBED_MODEL,
        "embedding": embedding,
        "preview": preview[:500],
    }
    temporary_file = cache_file.with_suffix(".json.tmp")
    temporary_file.write_text(json.dumps(data), encoding="utf-8")
    temporary_file.replace(cache_file)


def prune_embedding_cache(cache_dir: Path | None = None) -> int:
    """Remove entries for deleted, moved, changed, or differently modeled files."""
    cache_dir = cache_dir or _cache_dir()
    removed = 0

    for cache_file in cache_dir.glob("*.json"):
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            relative = data.get("path")
            if not isinstance(relative, str):
                cache_file.unlink()
                removed += 1
                continue

            path = (safety.WORKSPACE / relative).resolve()
            if not path.is_relative_to(safety.WORKSPACE) or not path.is_file():
                cache_file.unlink()
                removed += 1
                continue
            if data.get("embed_model") != EMBED_MODEL:
                cache_file.unlink()
                removed += 1
                continue
            if cache_file.name != f"{_file_hash(path)}.json":
                cache_file.unlink()
                removed += 1
                continue
        except (json.JSONDecodeError, OSError, ValueError):
            try:
                cache_file.unlink()
                removed += 1
            except OSError:
                pass

    for temporary_file in cache_dir.glob("*.tmp"):
        try:
            temporary_file.unlink()
        except OSError:
            pass

    return removed

# ----------------------------
# Main functions
# ----------------------------

def build_or_update_index(max_files: int = MAX_FILES_TO_EMBED) -> int:
    """
    Embed files in the repo (with caching).
    Returns number of files indexed.
    """
    cache_dir = _cache_dir()
    prune_embedding_cache(cache_dir)

    indexed = 0
    for path in safety.WORKSPACE.rglob("*"):
        if indexed >= max_files:
            break
        if not path.is_file() or _should_skip(path):
            continue
        if path.suffix.lower() not in CODE_EXTENSIONS:
            continue

        # Check cache
        cached = _load_cache(path)
        if cached:
            indexed += 1
            continue

        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
            if not content.strip():
                continue
            preview = content[:MAX_CHARS_PER_FILE]
            emb = _embed(preview)
            if emb:
                _save_cache(path, emb, preview)
                indexed += 1
        except (OSError, UnicodeDecodeError) as exc:
            logger.warning("Could not read file for embedding %s: %s", path, exc)
            continue

    return indexed

def find_relevant_files_embedding(query: str, max_files: int = 6) -> list[Path]:
    """
    Find most relevant files using embedding similarity.
    """
    prune_embedding_cache()
    query_emb = _embed(query)
    if not query_emb:
        return []

    scored: list[tuple[float, Path]] = []

    for cache_file in _cache_dir().glob("*.json"):
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            path = safety.WORKSPACE / data["path"]
            if not path.exists():
                continue
            emb = data["embedding"]
            score = _cosine_similarity(query_emb, emb)
            scored.append((score, path))
        except (json.JSONDecodeError, OSError, KeyError, TypeError, ValueError) as exc:
            logger.warning("Ignoring invalid embedding entry %s: %s", cache_file, exc)
            continue

    scored.sort(key=lambda x: x[0], reverse=True)
    return [p for score, p in scored[:max_files] if score > 0.25]  # threshold

def pack_context_embedding(query: str, max_files: int = 5, max_chars_per_file: int = 3500) -> str:
    """
    Build context block using embedding similarity.
    Falls back to empty string if nothing found.
    """
    # Make sure we have an index
    if not any(_cache_dir().glob("*.json")):
        build_or_update_index()

    files = find_relevant_files_embedding(query, max_files=max_files)
    if not files:
        return ""

    parts = ["=== Relevant files (embedding similarity) ==="]

    for path in files:
        try:
            rel = path.relative_to(safety.WORKSPACE)
            content = path.read_text(encoding="utf-8", errors="ignore")
            if len(content) > max_chars_per_file:
                content = content[:max_chars_per_file] + "\n\n...[truncated]"
            parts.append(f"\n--- {rel} ---\n{content}")
        except (OSError, UnicodeDecodeError) as exc:
            logger.warning("Could not build embedding context for %s: %s", path, exc)
            continue

    parts.append("\n=== End of automatic context ===")
    return "\n".join(parts)
