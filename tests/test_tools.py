from code_agent import tools
from code_agent.config import AgentConfig
from code_agent.safety import set_workspace


def test_write_read_and_list(workspace):
    set_workspace(workspace)

    assert "Wrote" in tools.write_file("src/app.py", "print('hi')\n")
    assert tools.read_file("src/app.py") == "print('hi')\n"
    assert "dir  src" in tools.list_dir(".")


def test_read_file_rejects_directory(workspace):
    set_workspace(workspace)
    (workspace / "src").mkdir()

    assert tools.read_file("src") == "Error: src is not a file"


def test_search_replace_is_exact_and_unique(workspace):
    set_workspace(workspace)
    path = workspace / "main.py"
    path.write_text("value = 1\nvalue = 1\n", encoding="utf-8")

    ambiguous = tools.search_replace("main.py", "value = 1", "value = 2")
    assert "found 2 times" in ambiguous

    result = tools.search_replace(
        "main.py", "value = 1", "value = 2", replace_all=True
    )
    assert "2 occurrence(s)" in result
    assert path.read_text(encoding="utf-8") == "value = 2\nvalue = 2\n"


def test_search_replace_missing_string_returns_preview(workspace):
    set_workspace(workspace)
    (workspace / "main.py").write_text("hello\n", encoding="utf-8")

    result = tools.search_replace("main.py", "missing", "new")

    assert "old_string not found" in result
    assert "hello" in result


def test_apply_edits_dry_run_then_apply(workspace):
    set_workspace(workspace)
    path = workspace / "main.py"
    path.write_text("x = 1\n", encoding="utf-8")
    edits = [{"path": "main.py", "old_string": "x = 1", "new_string": "x = 2"}]

    preview = tools.apply_edits(edits, dry_run=True)
    assert preview.startswith("DRY RUN")
    assert path.read_text(encoding="utf-8") == "x = 1\n"

    applied = tools.apply_edits(edits, dry_run=False)
    assert "Successfully applied 1 edit" in applied
    assert path.read_text(encoding="utf-8") == "x = 2\n"


def test_apply_edits_rejects_duplicate_matches(workspace):
    set_workspace(workspace)
    (workspace / "main.py").write_text("x = 1\nx = 1\n", encoding="utf-8")

    result = tools.apply_edits(
        [{"path": "main.py", "old_string": "x = 1", "new_string": "x = 2"}],
        dry_run=False,
    )

    assert "found 2 times" in result


def test_search_code_finds_regex_matches(workspace):
    set_workspace(workspace)
    (workspace / "main.py").write_text("def hello_world():\n    pass\n", encoding="utf-8")

    result = tools.search_code(r"def \w+", file_pattern="*.py")

    assert "main.py:1" in result
    assert "def hello_world" in result


def test_repo_map_lists_important_files(workspace):
    set_workspace(workspace)
    (workspace / "src").mkdir()
    (workspace / "README.md").write_text("# Project\n", encoding="utf-8")
    (workspace / "src" / "main.py").write_text("print('hi')\n", encoding="utf-8")
    (workspace / ".venv").mkdir()
    (workspace / ".venv" / "ignored.py").write_text("", encoding="utf-8")

    result = tools.repo_map(max_depth=3, max_files=80)

    assert "README.md" in result
    assert "main.py" in result
    assert "ignored.py" not in result


def test_run_shell_reports_output(workspace):
    set_workspace(workspace)

    result = tools.run_shell("python -c \"print('hello')\"")

    assert "hello" in result


def test_run_shell_blocks_dangerous_command(workspace):
    set_workspace(workspace)

    assert tools.run_shell("rm -rf /") == "Error: Command blocked by safety filter"


def test_execute_tool_confirmed_cancel(monkeypatch, workspace):
    set_workspace(workspace)
    monkeypatch.setattr(tools.console, "input", lambda prompt: "n")
    config = AgentConfig(require_confirmation=["write_file"])

    result = tools.execute_tool(
        "write_file",
        {"path": "main.py", "content": "no"},
        config,
    )

    assert result == "User cancelled the tool call"
    assert not (workspace / "main.py").exists()


def test_execute_tool_disabled(workspace):
    set_workspace(workspace)
    config = AgentConfig(disabled_tools=["run_shell"])

    result = tools.execute_tool("run_shell", {"command": "echo hi"}, config)

    assert result == "Tool 'run_shell' is disabled in config"
