from code_agent.config import AgentConfig, find_config_file, load_config
from code_agent.prompt import SlashCompleter


def test_load_config_defaults():
    config = AgentConfig()

    assert config.model == "qwen2.5-coder:14b"
    assert config.max_steps == 15
    assert config.auto_test is True


def test_find_and_load_yaml_config(workspace, monkeypatch):
    monkeypatch.chdir(workspace)
    (workspace / ".code-agent.yaml").write_text(
        "model: test-model\nmax_steps: 7\nauto_test: false\n",
        encoding="utf-8",
    )

    assert find_config_file(workspace) == workspace / ".code-agent.yaml"
    config = load_config(workspace)
    assert config.model == "test-model"
    assert config.max_steps == 7
    assert config.auto_test is False


def test_slash_completer_matches_commands():
    class Document:
        text_before_cursor = "/mem"

    completions = list(
        SlashCompleter().get_completions(Document(), complete_event=None)
    )

    assert [item.text for item in completions] == ["/memory", "/memories"]
