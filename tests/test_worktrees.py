from code_agent import safety, tools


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
