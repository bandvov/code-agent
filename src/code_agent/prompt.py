from prompt_toolkit import PromptSession
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.history import FileHistory
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from pathlib import Path

# All slash commands your agent supports
SLASH_COMMANDS = [
    "/help",
    "/clear",
    "/save",
    "/load",
    "/sessions",
    "/delete",
    "/tokens",
    "/remember",
    "/memory",
    "/memories",
    "/forget",
    "/forget-all",
    "/worktree",
    "/cleanup-worktree",
    "/worktrees",
    "exit",
    "quit",
]


class SlashCompleter(Completer):
    def get_completions(self, document, complete_event):
        text = document.text_before_cursor.lstrip()

        # Only complete when the line starts with / or is a known command
        if not text.startswith("/") and text not in {"ex", "exi", "qui", "quit"}:
            return

        for cmd in SLASH_COMMANDS:
            if cmd.startswith(text):
                yield Completion(cmd, start_position=-len(text))


def create_prompt_session() -> PromptSession:
    """Create a prompt session with history + slash autocomplete."""
    history_file = Path.home() / ".code-agent-history"
    history_file.parent.mkdir(parents=True, exist_ok=True)

    return PromptSession(
        history=FileHistory(str(history_file)),
        auto_suggest=AutoSuggestFromHistory(),
        completer=SlashCompleter(),
        complete_while_typing=True,
    )
