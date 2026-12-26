from code_agent import safety, tools
from code_agent import context


def _init_git_repo(path):
    safety.set_workspace(path)
    assert tools.run_shell("git init") != ""
    assert "[exit code" not in tools.run_shell(
        'git config user.email "test@example.com"'
    )
    assert "[exit code" not in tools.run_shell(
        'git config user.name "Test User"'
    )
    (path / "README.md").write_text("# Test\n", encoding="utf-8")
    assert "[exit code" not in tools.run_shell("git add README.md")
    assert "[exit code" not in tools.run_shell(
        'git -c commit.gpgsign=false commit -m "initial"'
    )


def test_create_worktree_switches_workspace(workspace):
    _init_git_repo(workspace)

    result = tools.create_worktree("test/worktree")

    assert result.startswith("Created isolated worktree")
    worktree = workspace / ".code-agent" / "worktrees" / "test-worktree"
    assert safety.WORKSPACE == worktree.resolve()
    assert tools.read_file("README.md") == "# Test\n"

    cleanup = tools.cleanup_worktree("test/worktree")
    assert safety.WORKSPACE == workspace.resolve()
    assert "Cleanup result:" in cleanup


def test_cleanup_restores_original_workspace(workspace):
    _init_git_repo(workspace)
    create_result = tools.create_worktree("test/restore")
    assert create_result.startswith("Created isolated worktree")

    tools.cleanup_worktree("test/restore")

    assert safety.WORKSPACE == workspace.resolve()


def test_create_worktree_rejects_invalid_branch_names(workspace):
    _init_git_repo(workspace)

    for branch_name in ("", "../escape", "bad name", "-leading", "bad..name"):
        result = tools.create_worktree(branch_name)
        assert result.startswith("Error:")


def test_cleanup_uses_active_branch_without_shell_injection(workspace):
    _init_git_repo(workspace)
    assert tools.create_worktree("safe/branch").startswith("Created")

    result = tools.cleanup_worktree("safe/branch")

    assert "Cleanup result:" in result
    assert tools.active_worktree() == "No active agent worktree."


def test_sessions_and_memory_survive_worktree_cleanup(workspace):
    from code_agent import memory, session

    _init_git_repo(workspace)
    safety.set_workspace(workspace)
    session.save_session("durable", [{"role": "user", "content": "keep"}], "model")
    memory.save_memory("keep memory", limit=10)

    assert tools.create_worktree("durable/state").startswith("Created")
    assert session.load_session("durable")["messages"][0]["content"] == "keep"
    assert memory.load_memories()[0]["content"] == "keep memory"

    assert tools.cleanup_worktree("durable/state").startswith("Cleanup result:")
    assert safety.WORKSPACE == workspace.resolve()
    assert session.load_session("durable")["messages"][0]["content"] == "keep"
    assert memory.load_memories()[0]["content"] == "keep memory"


def test_embedding_cache_follows_workspace_changes(workspace, tmp_path, monkeypatch):
    first = workspace / "first.py"
    first.write_text("first workspace", encoding="utf-8")
    second = tmp_path / "second"
    second.mkdir()
    (second / "second.py").write_text("second workspace", encoding="utf-8")

    monkeypatch.setattr(context, "_embed", lambda text: [1.0, 0.0])

    safety.set_workspace(workspace)
    assert context.build_or_update_index() >= 1
    assert context._cache_dir() == workspace / ".code-agent" / "embeddings"

    safety.set_workspace(second)
    assert context.build_or_update_index() >= 1
    assert context._cache_dir() == second / ".code-agent" / "embeddings"

    relevant = context.find_relevant_files_embedding("second", max_files=6)
    assert second / "second.py" in relevant


def test_embedding_cache_prunes_deleted_and_changed_files(workspace, monkeypatch):
    safety.set_workspace(workspace)
    context.set_embed_model("test-embed-model")
    source = workspace / "source.py"
    source.write_text("before", encoding="utf-8")
    monkeypatch.setattr(context, "_embed", lambda text: [1.0, 0.0])

    assert context.build_or_update_index() >= 1
    source.write_text("after", encoding="utf-8")

    removed = context.prune_embedding_cache()
    assert removed >= 1
    assert not any(context._cache_dir().glob("*.json"))

    assert context.build_or_update_index() >= 1
    source.unlink()
    assert context.prune_embedding_cache() >= 1


def test_embedding_cache_isolated_by_model(workspace, monkeypatch):
    safety.set_workspace(workspace)
    source = workspace / "model.py"
    source.write_text("model cache", encoding="utf-8")
    monkeypatch.setattr(context, "_embed", lambda text: [1.0, 0.0])

    context.set_embed_model("model-a")
    assert context.build_or_update_index() >= 1
    assert any(context._cache_dir().glob("*.json"))

    context.set_embed_model("model-b")
    assert context.prune_embedding_cache() >= 1
    assert not any(context._cache_dir().glob("*.json"))


def test_corrupt_embedding_cache_is_reported(workspace, caplog):
    safety.set_workspace(workspace)
    source = workspace / "source.py"
    source.write_text("source", encoding="utf-8")
    cache_dir = context._cache_dir()
    cache_file = cache_dir / f"{context._file_hash(source)}.json"
    cache_file.write_text("{broken", encoding="utf-8")

    assert context._load_cache(source) is None
    assert "Ignoring invalid embedding cache" in caplog.text
