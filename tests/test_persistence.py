from code_agent import memory, safety, session


def test_save_load_list_delete_session(workspace, monkeypatch):
    monkeypatch.chdir(workspace)
    messages = [{"role": "user", "content": "hello"}]

    path = session.save_session("test", messages, "test-model")
    loaded = session.load_session("test")

    assert path.name == "test.json"
    assert loaded["messages"] == messages
    assert any(item["name"] == "test" for item in session.list_sessions())
    assert session.delete_session("test")
    assert session.load_session("test") is None


def test_save_session_serializes_tool_objects(workspace, monkeypatch):
    monkeypatch.chdir(workspace)

    class Payload:
        def __init__(self):
            self.value = 42

    serializable = session._to_serializable(
        {"payload": Payload(), "items": (1, 2)}
    )

    assert serializable == {
        "payload": {"value": 42},
        "items": [1, 2],
    }


def test_memory_save_duplicate_limit_and_delete(workspace, monkeypatch):
    monkeypatch.chdir(workspace)

    first = memory.save_memory(" prefer pytest ", limit=2)
    duplicate = memory.save_memory("prefer pytest", limit=2)
    second = memory.save_memory("use type hints", limit=2)

    assert first["content"] == "prefer pytest"
    assert duplicate["content"] == "prefer pytest"
    assert len(memory.load_memories()) == 2
    assert memory.delete_memory("prefer pytest")
    assert memory.load_memories()[0]["content"] == "use type hints"


def test_clear_memories(workspace, monkeypatch):
    monkeypatch.chdir(workspace)
    memory.save_memory("temporary", limit=10)

    memory.clear_memories()

    assert memory.load_memories() == []


def test_sessions_and_memories_follow_workspace(workspace, tmp_path, monkeypatch):
    safety.set_workspace(workspace)
    session.save_session("workspace-a", [{"role": "user", "content": "a"}], "model")
    memory.save_memory("memory-a", limit=10)

    second = tmp_path / "workspace-b"
    second.mkdir()
    safety.set_workspace(second)

    assert session.load_session("workspace-a") is None
    assert memory.load_memories() == []

    session.save_session("workspace-b", [{"role": "user", "content": "b"}], "model")
    memory.save_memory("memory-b", limit=10)

    assert (workspace / ".code-agent" / "sessions" / "workspace-a.json").is_file()
    assert (second / ".code-agent" / "sessions" / "workspace-b.json").is_file()
    assert memory.load_memories()[0]["content"] == "memory-b"


def test_invalid_session_names_are_rejected(workspace):
    safety.set_workspace(workspace)

    assert session.load_session("../escape") is None
    assert session.delete_session("../escape") is False
    try:
        session.save_session("../escape", [], "model")
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid session name should raise")
