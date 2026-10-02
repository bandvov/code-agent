import typer
from rich.console import Console
from .agent import Agent
from .config import load_config, find_config_file
from .prompt import create_prompt_session

app = typer.Typer(help="Local-first AI coding agent (Ollama)")
console = Console()


@app.command()
def chat(
    model: str | None = typer.Option(None, help="Override model from config"),
    max_steps: int | None = typer.Option(None, help="Override max steps"),
):
    """Interactive coding agent REPL."""
    config = load_config()

    if model:
        config.model = model
    if max_steps is not None:
        config.max_steps = max_steps

    agent = Agent(config=config)
    session = create_prompt_session()

    console.print(f"[bold green]Code Agent[/bold green]  model={config.model}")

    config_path = find_config_file()
    console.print(f"Config: {config_path or 'defaults'}")
    console.print(
        "Commands: [bold]/help[/bold]  [bold]/clear[/bold]  "
        "[bold]/save[/bold]  [bold]/load[/bold]  [bold]/sessions[/bold]  "
        "[bold]/tokens[/bold]  [bold]exit[/bold]\n"
        "Tip: press [bold]Tab[/bold] to autocomplete commands\n"
    )

    while True:
        try:
            user = session.prompt("you> ").strip()
        except (KeyboardInterrupt, EOFError):
            console.print("\nBye")
            break

        if not user:
            continue
        if user.lower() in {"exit", "quit", "q"}:
            break

        agent.run(user)
        console.print()


if __name__ == "__main__":
    app()
