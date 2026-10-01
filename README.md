# Code Agent

A local-first AI coding agent that runs entirely on your machine using Ollama.

It can read and edit your codebase, run shell commands, search code, manage git, and keep conversation sessions — all without sending your code to the cloud.

## Features

- **Fully local** — works with any Ollama model
- Smart context packing (automatically finds relevant files)
- Multi-file edits with dry-run preview
- Planning step (`think` tool)
- Session persistence (`/save`, `/load`)
- Safety confirmations before writing files or running commands
- Repo map + code search
- Streaming responses

## Requirements

- Python 3.10+
- [Ollama](https://ollama.com) installed and running
- A coding model (recommended: `qwen2.5-coder:14b` or larger)

## Installation

```bash
git clone <your-repo-url> code-agent
cd code-agent

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# Install in editable mode
pip install -e .
```

## Usagetext

```
you> Add input validation to the register endpoint
you> Fix the bug in auth.py
you> Write tests for the payment service
you> Show me the current git diff
```

## Built-in commands

|Command|Description|
|-------|-----------|
|`/clear`| Reset conversation history|
|`/save [name]`|Save current session|
|`/load <name>`|Load a saved session|
|`/sessions`|List saved sessions|
|`/delete <name>`|Delete a session|
|`exit / quit`|Quit the agent|

Sessions are stored in `.code-agent/sessions/` inside your project.

## Configuration

Create a `.code-agent.yaml` file in the root of your project:

```yaml
model: qwen2.5-coder:14b
max_steps: 20

system_prompt_extra: |
  This is a FastAPI project using Poetry and pytest.
  Prefer type hints and async where appropriate.

require_confirmation:
  - write_file
  - search_replace
  - apply_edits
  - run_shell
```
The agent automatically discovers this file by walking up the directory tree.

## Available Tools

|Tool|Purpose|
|----|-------|
|`think`|Plan before acting|
|`repo_map`|Overview of the project structure|
|`read_file`|Read a file|
|`search_code`|Search the codebase|
|`list_dir`|List directory contents|
|`search_replace`|Precise single-file edit|
|`apply_edits`|Multi-file edits with dry-run|
|`write_file`|Create or overwrite a file|
|`run_shell`|Run terminal commands|
|`git_status`|Show git status|
|`git_diff`|Show git diff|

## Tips

- Prefer larger coding models (14B+) for better tool use and reasoning.
- Be specific in your requests.
- Let the agent show a dry-run preview (apply_edits) before applying big changes.
- Use /clear when switching to a completely different task.




