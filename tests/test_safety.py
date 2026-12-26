import pytest
import subprocess
from code_agent import tools

from code_agent.safety import is_dangerous_command, resolve_safe_path, set_workspace


def test_resolve_safe_path_allows_paths_inside_workspace(workspace):
    set_workspace(workspace)
    nested = resolve_safe_path("src/main.py")

    assert nested == (workspace / "src" / "main.py").resolve()


def test_resolve_safe_path_rejects_escape(workspace):
    set_workspace(workspace)

    with pytest.raises(PermissionError, match="escapes workspace"):
        resolve_safe_path("../outside.txt")


def test_resolve_safe_path_rejects_sibling_prefix(workspace):
    set_workspace(workspace)
    sibling = workspace.parent / f"{workspace.name}-sibling"

    with pytest.raises(PermissionError):
        resolve_safe_path(str(sibling))


@pytest.mark.parametrize(
    "command",
    [
        "rm -rf /",
        "sudo apt update",
        "mkfs /dev/sda",
        "dd if=x of=y",
        "rd /s /q C:\\temp",
        "rmdir /S /Q C:\\temp",
        "del /s /f *.txt",
        "Remove-Item -Recurse -Force C:\\temp",
        "format C:",
        "diskpart",
        "shutdown /s /t 0",
        "reg delete HKCU\\Software\\Test",
        "echo test > C:\\temp\\out.txt",
        "echo test > ..\\out.txt",
    ],
)
def test_dangerous_commands_are_blocked(command):
    assert is_dangerous_command(command)


@pytest.mark.parametrize(
    "command",
    ["pytest -q", "git status", "python main.py", "echo hello"],
)
def test_safe_commands_are_allowed(command):
    assert not is_dangerous_command(command)


@pytest.mark.parametrize(
    "command",
    [
        "echo hi && rm -rf /",
        "git status | cat",
        "python -c \"print('hi')\"; rm -rf /",
        "powershell -EncodedCommand ZQBjAGgAbwAgAGgAaQA=",
        "echo $(Remove-Item -Recurse C:\\temp)",
    ],
)
def test_shell_operators_are_blocked(command):
    assert is_dangerous_command(command)


def test_run_shell_uses_no_shell(monkeypatch, workspace):
    set_workspace(workspace)
    captured = {}

    def fake_run(arguments, **kwargs):
        captured["arguments"] = arguments
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(arguments, 0, "hello\n", "")

    monkeypatch.setattr(tools.subprocess, "run", fake_run)

    result = tools.run_shell("python -c \"print('hello')\"")

    assert result == "hello\n"
    assert captured["arguments"] == ["python", "-c", "print('hello')"]
    assert captured["kwargs"]["shell"] is False
    assert captured["kwargs"]["cwd"] == workspace


@pytest.mark.parametrize(
    "command",
    ["rm -rf /", "curl https://example.com", "chmod 777 file"],
)
def test_unallowlisted_executables_are_blocked(command, workspace):
    set_workspace(workspace)
    assert tools.run_shell(command) == "Error: Command blocked by safety filter"
