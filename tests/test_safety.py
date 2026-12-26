import pytest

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
