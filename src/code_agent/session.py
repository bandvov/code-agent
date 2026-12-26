from pathlib import Path
import json
from datetime import datetime
from typing import Any
import re
import logging
from . import safety

logger = logging.getLogger(__name__)

def _sessions_dir() -> Path:
    return safety.DATA_WORKSPACE / ".code-agent" / "sessions"


def _ensure_sessions_dir() -> Path:
    sessions_dir = _sessions_dir()
    sessions_dir.mkdir(parents=True, exist_ok=True)
    return sessions_dir


def _valid_session_name(name: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name))


def _to_serializable(obj: Any) -> Any:
    """Convert Ollama / pydantic objects into plain JSON-serializable data."""
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj

    if isinstance(obj, dict):
        return {k: _to_serializable(v) for k, v in obj.items()}

    if isinstance(obj, (list, tuple)):
        return [_to_serializable(item) for item in obj]

    # Pydantic v2
    if hasattr(obj, "model_dump"):
        return _to_serializable(obj.model_dump())

    # Pydantic v1
    if hasattr(obj, "dict"):
        return _to_serializable(obj.dict())

    # Objects with __dict__
    if hasattr(obj, "__dict__"):
        return _to_serializable(vars(obj))

    # Fallback: string representation
    return str(obj)


def list_sessions() -> list[dict[str, Any]]:
    sessions_dir = _ensure_sessions_dir()
    sessions = []
    for file in sorted(sessions_dir.glob("*.json"), reverse=True):
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
            sessions.append({
                "name": file.stem,
                "updated": data.get("updated", "unknown"),
                "messages": len(data.get("messages", [])),
                "model": data.get("model", "?"),
            })
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("Skipping unreadable session %s: %s", file, exc)
            continue
    return sessions


def save_session(name: str, messages: list[dict], model: str) -> Path:
    """Save messages to a session file (safe for Ollama tool_calls objects)."""
    if not _valid_session_name(name):
        raise ValueError("Invalid session name")
    sessions_dir = _ensure_sessions_dir()
    path = sessions_dir / f"{name}.json"

    data = {
        "name": name,
        "model": model,
        "updated": datetime.now().isoformat(timespec="seconds"),
        "messages": _to_serializable(messages),
    }

    temporary_path = path.with_suffix(".json.tmp")
    temporary_path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    temporary_path.replace(path)
    return path


def load_session(name: str) -> dict[str, Any] | None:
    if not _valid_session_name(name):
        return None
    path = _sessions_dir() / f"{name}.json"
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Could not load session %s: %s", path, exc)
        return None


def delete_session(name: str) -> bool:
    if not _valid_session_name(name):
        return False
    path = _sessions_dir() / f"{name}.json"
    if path.is_file():
        path.unlink()
        return True
    return False
