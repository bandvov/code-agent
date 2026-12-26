# Code Agent
A local-first AI coding agent that runs entirely on your machine using Ollama.

It can read and edit your codebase, run shell commands, search code, manage git, run tests, recover from errors, and optionally work in an isolated git worktree — all without sending your code to the cloud.

## Features
- **Fully local** — works with any Ollama model
- Smart context packing (automatically finds relevant files)
- Multi-file edits with dry-run preview
- Planning step (`think` tool)
- Automatic test running after edits
- Error recovery (detects failures and forces fix loops)
- Optional git worktree isolation
- Session persistence (`/save`, `/load`)
- Long-term project memory (`/remember`, `/memory`, `/forget`)
- Safety confirmations before writing files or running commands
- Repo map + code search
- Streaming responses

## Requirements
- Python 3.10+
- [Ollama](https://ollama.com) installed and running
- A coding model (recommended: `qwen2.5-coder:14b` or larger)
- Git (optional, required for worktree features)

## Installation
```bash
git clone <your-repo-url> code-agent
cd code-agent

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# Install in editable mode
pip install -e .
```

## Usage
```
you> What does this project do?
you> Add input validation to the register endpoint
you> Fix the bug in auth.py when password is empty
you> Refactor the UserService to use dependency injection
you> Write tests for the payment module
you> Show me the git diff
```

## Built-in commands
|Command|Description|
|-------|-----------|
|`/clear`| Reset conversation history|
|`/save [name]`|Save current session|
|`/load <name>`|Load a saved session|
|`/sessions`|List saved sessions|
|`/delete <name>`|Delete a session|
|`/remember <text>`|Save a long-term project memory|
|`/memory`|List saved memories|
|`/forget <id/text>`|Forget a memory|
|`/forget-all`|Clear all memories|
|`exit / quit`|Quit the agent|

Sessions are stored in `.code-agent/sessions/` inside your project.
Memories are stored in `.code-agent/memory.json` inside your project and are
included automatically in future sessions.

## Configuration
Create a `.code-agent.yaml` file in the root of your project:

```yaml
model: qwen2.5-coder:14b
max_steps: 20

# Automatically run tests after code changes
auto_test: true

# Work in an isolated git worktree + branch
use_worktree: false
memory_enabled: true
memory_limit: 20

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
|`remember`|Save a durable project fact or preference|
|`recall`|List long-term project memories|
|`forget`|Remove a memory by ID or exact text|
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
|`run_tests`|Detect and run the project test suite|
|`create_worktree`|Create isolated git worktree + branch|
|`cleanup_worktree`|Remove a worktree and its branch|
|`list_worktrees`|List existing git worktrees|

## Automatic Testing
When `auto_test: true`, the agent is encouraged to run tests after making code changes. It automatically detects common test runners (`pytest`, `npm test`, `cargo test`, `go test`, etc.).

## Error Recovery
If a tool fails or tests fail, the agent enters recovery mode:Analyzes the error
Re-reads relevant context
Attempts to fix the problem
Re-runs tests when appropriate

## Git Worktree Isolation
When `use_worktree: true` (or when requested), the agent can create an isolated branch and worktree under `.code-agent/worktrees/`. This keeps experimental changes safely separated from your main working tree.

## Tips
- Prefer larger coding models (14B+) for better tool use and reasoning.
- Be specific in your requests.
- Let the agent show a dry-run preview (`apply_edits`) before applying big changes.
- Use `/clear` when switching to a completely different task.
- Add `.code-agent/` to your `.gitignore` if you don’t want to commit sessions or worktrees.




