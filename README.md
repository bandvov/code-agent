# Code Agent
A local-first AI coding agent that runs entirely on your machine using Ollama.

It can read and edit your codebase, run shell commands, search code, manage git, run tests, recover from errors, and optionally work in an isolated git worktree — all without sending your code to the cloud.

## Features
- **Fully local** — works with any Ollama model
- Smart embedding-based context packing
- Multi-file edits with dry-run preview
- Planning step (`think` tool)
- Automatic test detection and execution after edits
- Error recovery (detects failures and forces fix loops)
- Optional Git worktree isolation with branch validation
- Workspace-safe file operations
- Destructive-command and outside-workspace redirection blocking
- Atomic session and memory persistence (`/save`, `/load`)
- Long-term project memory (`/remember`, `/memory`, `/forget`)
- Safety confirmations before writing files or running commands
- Configurable tool disabling
- Repo map + code search
- Streaming responses
- Workspace-aware embedding caches
- Slash-command completion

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

# Include the development/test dependencies
pip install -e ".[dev]"
```

Windows PowerShell activation is:

```powershell
.venv\Scripts\Activate.ps1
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
|`/help`|Show available commands|
|`/save [name]`|Save current session|
|`/load <name>`|Load a saved session|
|`/sessions`|List saved sessions|
|`/delete <name>`|Delete a session|
|`/remember <text>`|Save a long-term project memory|
|`/memory`|List saved memories|
|`/forget <id/text>`|Forget a memory|
|`/forget-all`|Clear all memories|
|`/worktree [branch]`|Create an isolated Git worktree and switch to it|
|`/cleanup-worktree [branch]`|Remove the active worktree and branch|
|`/worktrees`|List Git worktrees|
|`/tokens`|Show token usage for the current session|
|`exit / quit`|Quit the agent|

Sessions are stored in `.code-agent/sessions/` inside the original project
workspace. Memories are stored in `.code-agent/memory.json` inside the original
workspace and are included automatically in future sessions.

When a worktree is active, file and shell operations use the worktree while
sessions and memories remain in the original project workspace. Session and
memory JSON writes are atomic, and session names are validated.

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

# Optionally disable tools entirely
disabled_tools: []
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
|`active_worktree`|Show the active agent worktree and branch|

## Automatic Testing
When `auto_test: true`, the agent is encouraged to run tests after making code changes. It detects pytest, Django, unittest, npm, Cargo, Go, and Make projects.

## Development Tests
Run the test suite with:

```bash
python -m pytest
```

The suite covers configuration, safety, file tools, sessions, memories,
workspace-aware embedding caches, worktrees, test detection, prompts,
and worktree persistence. It also creates a terminal coverage report and
`coverage.xml` after each run.

To run tests without coverage reporting:

```bash
python -m pytest -o addopts="-q"
```

## Workspace and Shell Safety
File operations are resolved beneath the active workspace. Paths that escape
the workspace or use a sibling-prefix name are rejected.

Shell execution blocks destructive Unix and Windows commands, privilege
escalation attempts, redirection outside the workspace, and null bytes.
Dangerous tool calls also require confirmation when listed in
`require_confirmation`.

`run_shell` uses argument-based subprocess execution without a system shell.
Only a predefined allowlist of development executables is accepted, and shell
operators such as `&&`, `|`, `;`, redirection, command substitution, and
backticks are rejected. Git worktree operations use argument-based Git calls
independently of `run_shell`.

## Error Recovery
If a tool fails or tests fail, the agent enters recovery mode:Analyzes the error
Re-reads relevant context
Attempts to fix the problem
Re-runs tests when appropriate

Corrupt session, memory, or embedding-cache files are reported through logging
instead of being treated as successful empty data. Session-save failures and
optional repository/embedding initialization failures are shown clearly.

## Git Worktree Isolation
When `use_worktree: true` or when `/worktree [branch]` is used, the agent creates
a branch and worktree under `.code-agent/worktrees/`. File and shell operations
then switch to that worktree until `/cleanup-worktree [branch]` is used.

Branch names are validated, Git operations use argument-based subprocess calls,
and only one agent worktree can be active at a time.
Cleanup restores the original workspace and preserves sessions and memories
stored in the original project directory.

## Tips
- Prefer larger coding models (14B+) for better tool use and reasoning.
- Be specific in your requests.
- Let the agent show a dry-run preview (`apply_edits`) before applying big changes.
- Use `/clear` when switching to a completely different task.
- Add `.code-agent/` to your `.gitignore` if you don’t want to commit sessions or worktrees.




