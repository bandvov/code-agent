import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any
from . import safety

logger = logging.getLogger(__name__)


def _memory_file() -> Path:
    return safety.DATA_WORKSPACE / ".code-agent" / "memory.json"


def _ensure_memory_dir() -> Path:
    memory_file = _memory_file()
    memory_file.parent.mkdir(parents=True, exist_ok=True)
    return memory_file


def load_memories() -> list[dict[str, Any]]:
    memory_file = _memory_file()
    if not memory_file.is_file():
        return []

    try:
        data = json.loads(memory_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        logger.warning("Could not parse memory file %s: %s", memory_file, exc)
        return []
    except OSError as exc:
        logger.warning("Could not read memory file %s: %s", memory_file, exc)
        return []

    if isinstance(data, list):
        return [
            {"id": index + 1, "content": str(item)}
            for index, item in enumerate(data)
        ]
    if isinstance(data, dict):
        memories = data.get("memories", [])
        if isinstance(memories, list):
            return [item for item in memories if isinstance(item, dict)]
    return []


def list_memories() -> list[dict[str, Any]]:
    return load_memories()


def save_memory(content: str, limit: int = 100) -> dict[str, Any] | None:
    content = content.strip()
    if not content:
        return None

    memories = load_memories()
    for memory in memories:
        if str(memory.get("content", "")).strip() == content:
            return memory

    memory_ids = []
    for memory in memories:
        try:
            memory_ids.append(int(memory.get("id", 0)))
        except (TypeError, ValueError):
            continue
    memory_id = max(memory_ids, default=0) + 1
    memory = {
        "id": memory_id,
        "content": content,
        "created": datetime.now().isoformat(timespec="seconds"),
    }
    memories.append(memory)
    if limit > 0:
        memories = memories[-limit:]

    memory_file = _ensure_memory_dir()
    temporary_file = memory_file.with_suffix(".json.tmp")
    temporary_file.write_text(
        json.dumps({"memories": memories}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    temporary_file.replace(memory_file)
    return memory


def add_memory(content: str, limit: int = 100) -> dict[str, Any] | None:
    return save_memory(content, limit=limit)


def delete_memory(reference: str | int) -> bool:
    memories = load_memories()
    remaining = []
    removed = False

    if isinstance(reference, int) or str(reference).strip().isdigit():
        target_id = int(reference)
        for memory in memories:
            try:
                matches = int(memory.get("id", 0)) == target_id
            except (TypeError, ValueError):
                matches = False
            if matches:
                removed = True
            else:
                remaining.append(memory)
    else:
        target = str(reference).strip().lower()
        for memory in memories:
            if str(memory.get("content", "")).strip().lower() == target:
                removed = True
            else:
                remaining.append(memory)

    if removed:
        memory_file = _ensure_memory_dir()
        temporary_file = memory_file.with_suffix(".json.tmp")
        temporary_file.write_text(
            json.dumps({"memories": remaining}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        temporary_file.replace(memory_file)
    return removed


def forget_memory(reference: str | int) -> bool:
    return delete_memory(reference)


def clear_memories() -> None:
    memory_file = _ensure_memory_dir()
    temporary_file = memory_file.with_suffix(".json.tmp")
    temporary_file.write_text(
        json.dumps({"memories": []}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    temporary_file.replace(memory_file)


def format_memories(limit: int | None = None) -> str:
    memories = load_memories()
    if limit is not None:
        memories = memories[-limit:]
    if not memories:
        return ""
    lines = [
        f"{index}. {memory['content']}"
        for index, memory in enumerate(memories, start=1)
    ]
    return "Long-term project memory:\n" + "\n".join(lines)
