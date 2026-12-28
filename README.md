# Conspiracy

![Conspiracy showing a parent terminal beside five Git worktrees](docs/navigator.png)

Conspiracy is a keyboard-driven agent navigator for Omarchy. Select a folder or Git worktree to see its live terminal, switch to **Changes** to review the checkout, or press **Ctrl+T** for a shell in the same directory. The screenshot shows a disposable project with simulated agent output.

## First run

Open **Conspiracy** in the Omarchy launcher or run `conspire open /path/to/folder`. The current directory is the default. Use **Ctrl+O** to choose another. Pick a harness on the [launch screen](docs/launch.png) and press **Enter**. Each directory gets one Conspiracy session. Returning to it reattaches to that session.

In a regular directory, **Ctrl+D** runs a worker directly against your files. Conspiracy leaves the directory’s Git setup alone. This also works for a subdirectory inside a larger checkout. Stop or clear the existing session before launching another there.

At a Git worktree root, **Ctrl+D** dispatches a worker. Give it a task and a new branch name. Conspiracy branches from the selected checkout's committed HEAD and runs the worker there. Unsaved and uncommitted changes stay in the original tree. You can also dispatch into an idle existing checkout. **Ctrl+N** creates just the checkout.

Type a branch name or a short title. The dialog previews how spaces turn into hyphens. For example, `feature/Search improvements` becomes `feature/Search-improvements`. Choose a new branch name and make sure the repository has a first commit.

Running, finished, failed and idle sessions have distinct indicators. Hover a row for its path and state. Closing the window detaches. **Stop** terminates the selected agent and discards terminal history after confirmation. **Clear** removes an exited session. Both preserve the worktree and branch. A reboot ends tmux sessions. Git worktrees remain discoverable.

## Install from source

Use Linux with [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25), Clang, CMake, Qt 6, Git, tmux and libvterm. For example, on Omarchy with the Blood compiler installed under `~/.blood`, install any missing dependencies and build with the following commands.

```sh
omarchy-pkg-add base-devel clang cmake qt6-base qt6-declarative qt6-wayland qt6-svg git tmux libvterm python uv
bin/test
cmake --install build --prefix "$HOME/.local"
conspire setup-laya
conspire skill install codex
conspire skill install claude
```

The launcher needs `~/.local/bin` on PATH. Use an installed and configured Codex, Claude Code, Antigravity, OpenCode or Pi CLI. Python 3 supports local routing. The app uses your existing Omarchy provider dispatchers. Choose the skill install target for your harness from `codex`, `claude`, `agy`, `pi` or `opencode`. The installer refuses to overwrite different skill contents. Reopen the agent after installing.

Interactive parents use the provider's normal model and permission settings. Codex workers run `codex exec --sandbox workspace-write`. Claude workers use `claude --print --permission-mode acceptEdits`. Antigravity uses `agy --mode accept-edits --print`. Pi and OpenCode use their noninteractive modes. Dispatch authorizes the worker to edit its checkout and may use your provider subscription. Git worktrees share repository metadata, configuration and machine access. Use trusted repositories and review worker output before integration.

## Keys

| Keys | Action |
| --- | --- |
| Ctrl+O | Open a folder |
| Ctrl+K | Search branches, agents and models |
| Alt+↑ / Alt+↓ | Switch worktrees |
| Enter | Launch the chosen parent in an idle folder or worktree |
| Ctrl+N | Create a worktree |
| Ctrl+D | Dispatch a worker |
| Ctrl+Enter | Submit from the task field |
| Ctrl+T | Launch the desktop terminal in the selected directory |
| Ctrl+G | Toggle agent and uncommitted changes |
| Ctrl+R | Refresh worktrees and the visible diff |
| Ctrl+Shift+C / Ctrl+Shift+V | Copy a mouse selection or paste |
| F1 / Ctrl+? | Show shortcuts |
| Ctrl+W / Ctrl+Q | Close the window |

**Ctrl+T** opens an independent terminal in the selected directory. On Omarchy, inspect its diagnostics with `journalctl --user -t conspiracy-terminal`. Closing that terminal leaves the agent in its tmux session.

The app follows Omarchy's theme, rounding, text size and language. English, Danish and Arabic are included. Provider output and CLI diagnostics keep their own language.

## Routing

The CPU classifier uses the [Laya classic English checkpoint](https://huggingface.co/convaiinnovations/laya). `setup-laya` creates a private Python environment with uv and verifies pinned weights. Allow about 2 GB plus download caches. The first classification starts an offline process that exits after five minutes of inactivity. Parents can launch without Laya. For workers, a missing classifier stops dispatch before any branches are created.

```sh
conspire providers
conspire route 'Correct a typo in README.md'
conspire route 'Add tests for the parser' agy
conspire route 'Review these changes' ollama
```

`route` previews a decision without launching a model for the task. Check `agent`, `harness`, `model`, `tier`, `retry` and `fallbacks`. Each entry in `candidates` includes a score, percentage used (−1 when unknown), previous successes and failures, and any reason for exclusion. Model availability and sign-in depend on the harness. The preview in **Ctrl+D** runs after a short typing pause.

1. Laya classifies the prompt by difficulty and type of work. Put important requirements first because its English encoder has a 512-token context.
2. Conspiracy examines up to 32 referenced files inside the selected directory, reading at most 32 KiB each. File counts, size, import counts and build manifests can raise the tier. This analysis stays local. A worker gets the full task and can inspect its own working directory.
3. Automatic mode favors local Ollama for fast jobs, Codex for implementation, Claude for design and writing, and Antigravity for testing. Omarchy’s preferred agent gets a small bonus. These are initial preferences. Fresh usage limits and local results can change the winner.
4. The highest eligible score wins. A named profile pins the provider and overrides usage preferences. For one automatic worker, the desktop starts with the previewed profile if it is still eligible. Parallel tasks are routed independently.
5. Workers record exit outcomes by harness, model and category under `$XDG_STATE_HOME/conspiracy/history`. The counters lose weight over time as more runs complete. They store no prompts. A zero exit does not establish that the patch is correct.

On an ordinary failure, a worker can retry **once** in the same checkout with the next distinct tier on its profile. Partial edits remain. Ollama, deep-tier workers, exit 2, signals and exits of 125 or higher skip this retry. Set `CONSPIRACY_RETRY=0` to disable both retries and handoffs.

### Continuing at a usage limit

Workers default to **Automatic**. For an interactive parent, choose **Automatic** before launch to enable handoffs. A named profile pins the session to that profile. Sessions started on Ollama always stay local.

```sh
# Start a parent with automatic provider selection
conspire start "$id" auto

# Start a worker on Codex and allow Claude to take over
CONSPIRACY_AUTO=codex,claude conspire work "$id" 'Finish the parser tests' auto:codex

# Allow initial routing and same-profile retries only
CONSPIRACY_FAILOVER=0 conspire open .
```

Conspiracy watches for provider limit messages and checks Omarchy usage when a harness exits with an error. Detection depends on the harness output. When a limit is detected, the router rechecks the original pool of alternatives in `fallbacks`. It skips exhausted providers and their aliases, preserves the worker’s task category and current tier, and allows up to two switches in the same terminal and directory. A local 15-minute cooldown keeps recently exhausted accounts out of automatic selection. If no eligible replacement is available, a blocked interactive session stays open while its harness is still running.

The next provider receives the worker’s original task, brief notes from visible terminal output and, in Git, a short list of changed files. Interactive sessions rely on the visible conversation. Private model context is unavailable. Conspiracy keeps a bounded buffer in memory and filters common credential patterns from notes. **Other sensitive text may still be shared** and the original worker task is passed verbatim. Pin a provider or restrict `CONSPIRACY_AUTO` to trusted profiles. A switch may use another subscription.

By default, an already loaded local Ollama model can write the summary. To use a specific installed model, run `CONSPIRACY_SUMMARY_MODEL=qwen4 conspire open .`. If summarization fails or is disabled with `CONSPIRACY_SUMMARY_MODEL=off`, Conspiracy uses short excerpts. The navigator shows the transition. In `list`, `read` or `wait`, check `previous`, `agent`, `model`, `attempt` and `handoff` (`ollama` or `extract`).

### Models and harnesses

| Profile | Fast | Standard | Deep |
| --- | --- | --- | --- |
| `codex` | gpt-6-luna | gpt-6.2-sol | gpt-6.3-astra |
| `claude` | haiku | sonnet | opus |
| `agy` (Antigravity) | gemini-4-neon-low | gemini-4-neon-medium | gemini-4-carbon-high |
| `ollama` via OpenCode | Local tool model | Local tool model | Local tool model |
| `opencode` | opencode/deepseek-v4.1-flash-free | opencode/big-pickle | opencode/big-pickle |
| `pi` | anthropic/claude-haiku-4-5 | anthropic/claude-sonnet-4-6 | anthropic/claude-opus-4-6 |

Check model IDs with `agy models`, `opencode models` or `pi --list-models`. Override any entry with `CONSPIRACY_<PROFILE>_<TIER>`, such as `CONSPIRACY_CODEX_DEEP` or `CONSPIRACY_OLLAMA_FAST=qwen4`. Use uppercase and replace hyphens with underscores. Generic Pi and OpenCode profiles require an explicit selection by default. `CONSPIRACY_AUTO=ollama,codex` limits automatic routing to those profiles. Set `CONSPIRACY_AUTO=ollama` to keep automatic model selection local.

### Local Ollama

Install Ollama and OpenCode. For the Qwen example, try `ollama run qwen4` once, exit the chat, then check `ollama list` and `opencode models`. Choose **Ollama · OpenCode** or pin `ollama` at the CLI. Conspiracy queries the loopback Ollama API for installed, tool-capable models and prefers `qwen4:latest`. It never pulls weights. Tags marked as cloud or remote are excluded. Use `CONSPIRACY_OLLAMA_PORT` for a loopback port other than 11434.

```sh
conspire --repo "$PWD" list
conspire --repo "$PWD" work "$id" 'Explain the structure of this folder' ollama
```

The worker uses `opencode run --standalone --model ollama/qwen4:latest` with Ollama enabled on loopback. If a pinned local model is unavailable, dispatch fails without choosing a cloud model. OpenCode tools and extensions retain their own network permissions. For context settings see [Ollama’s OpenCode guide](https://docs.ollama.com/integrations/opencode).

### Providers and accounts

Add an array in `~/.config/conspiracy/providers.json` or under `$XDG_CONFIG_HOME`. Profiles use an existing adapter and its authentication. Supply exact model IDs from the harness. For example, the following maps a DeepSeek profile to OpenCode and a second Codex profile to an Omarchy account. Replace the sample IDs before use.

```json
[
  {"name":"deepseek","harness":"opencode","usage":"deepseek","automatic":false,
   "fast":"deepseek/deepseek-chat","standard":"deepseek/deepseek-chat","deep":"deepseek/deepseek-reasoner"},
  {"name":"work","harness":"codex","account":"acct2","automatic":true,
   "fast":"gpt-6-luna","standard":"gpt-6.2-sol","deep":"gpt-6.3-astra"}
]
```

Omarchy’s local `agents/usage` records provide the highest consumed percentage across open limits. Automatic selection excludes accounts at their configured threshold (95% by default). Stale data and measurements older than 30 minutes are ignored. No usage refresh runs during dispatch. To opt another Codex or Claude subscription into routing, use its ID from `omarchy agent account list`. Its config home is set for that child only. The desktop account stays selected. Keep profiles for different organizations out of the same automatic pool if tasks should stay separate.

## Orchestration

The bundled [orchestration skill](skills/conspiracy-orchestration/SKILL.md) teaches a parent to assign independent work, wait for results, review the actual patches and test the combined change. Try asking a parent to “Use Conspiracy to split the parser tests and the documentation into separate worktrees. Report the results before integrating.”

The CLI emits JSON by default. Put global options before the command. Copy IDs from `list` or from the dispatch result. Commands below illustrate a single worker with `jq` extracting its ID.

```sh
repo=$(git rev-parse --show-toplevel)
conspire --repo "$repo" list
worker=$(conspire --repo "$repo" spawn tests/cache 'Add cache expiry tests and run them' codex)
id=$(printf '%s' "$worker" | jq -r .id)
path=$(printf '%s' "$worker" | jq -r .path)
conspire --repo "$repo" read "$id"
conspire --repo "$repo" wait "$id" 120
conspire --repo "$path" changes
```

`wait` blocks on Linux file events. A timeout leaves the session intact. Check `tree.state` and `tree.exit` in the returned report. An exited worker may have failed. `read` includes the visible screen and up to 200 earlier lines. `changes` includes Git status, untracked names and up to 256 KiB of tracked diff. Check committed changes with Git separately.

Use `start ID [AGENT]` for a parent, `work ID TASK [AGENT]` for an idle tree, `send ID TEXT` for one line to a running parent and `stop ID` to discard a session. Sending a line presses Enter and can answer an approval prompt. Inspect the current screen first. Prompts can be visible to local process inspection and terminal history. Keep secrets out of them.

### Parallel dispatch

For a file-scoped list of independent tasks, select the split option in **Ctrl+D** or run the following command.

```sh
conspire dispatch polish $'- Document the shortcuts in README.md\n- Add layout tests in tests/test_ui.py'
```

Conspiracy creates `polish-1` and `polish-2` when the tasks can run independently. The planner accepts two to eight bullet or numbered lines with distinct file paths. It keeps the request together if a line lacks a file, the tasks appear dependent, or the directory lacks worktree isolation. Check `context.parts` in `route` before dispatch. The file and dependency checks are heuristic. Use `spawn` to force a single new branch or `work` to run in place.

Run `conspire batch jobs.json` with up to 16 independent assignments. Each new branch starts at the same commit. The returned array preserves assignment order.

```json
[
  {"branch":"tests/search","task":"Cover empty queries and Unicode input. Run the parser tests.","agent":"codex"},
  {"branch":"docs/search","task":"Document query syntax with two examples.","agent":"claude"}
]
```

Conspiracy checks the assignments and classifies all tasks before creating worktrees. Git operations and launches can still fail midway. Inspect `list` before retrying. A batch never merges branches. Start dependent work after reviewing and integrating prerequisites.

## NVIDIA NOCA

Conspiracy provides an opt-in stdio MCP server for [NOCA's host relay](https://github.com/NVIDIA/NOCA/blob/main/docs/mcp-support.md). It opens no network listener. Install and configure NOCA separately on the host managing your isolated sandbox. Register as the same user that runs Conspiracy, with the intended directory fixed in the command.

```sh
repo=$(git rev-parse --show-toplevel)
noca mcp add conspiracy --execution-host host --command "$(command -v conspire)" \
  --summary 'Inspect Conspiracy sessions and read recent terminal output' \
  -- --repo "$repo" mcp
noca mcp check conspiracy
```

The default tools are `sessions` and `read`. Read access exposes terminal content across the configured folder or worktrees. For input, choose the exact parent ID from `conspire list` and explicitly register it with `--control`. Replace `$id` and `$target` with the desired worktree ID and existing NOCA sandbox.

```sh
noca mcp add conspiracy --replace --execution-host host --command "$(command -v conspire)" \
  --summary 'Inspect sessions and send a message to the selected Conspiracy parent' \
  -- --repo "$repo" mcp --control "$id"
noca mcp check conspiracy
noca sandbox mcp sync "$target"
noca mcp check conspiracy --sandbox "$target"
```

The third tool, `send`, only accepts one line for a running parent at the designated ID. Treat this as permission to act through that agent, including after a restart at the same worktree path. Retain NOCA tool approvals. Remove the registration with `noca mcp remove conspiracy` and resync the sandbox when finished.

## Implementation and verification

- [Blood core](core/src) owns the public CLI, Git discovery and creation, session lifecycle, batch dispatch, routing policy, event waits and MCP. Machine-readable commands run without Qt or a display.
- [Qt Quick client](src) runs the same CLI asynchronously. A single libvterm view connects to the selected tmux client through a PTY. Switching worktrees closes only that client. The dedicated tmux server uses its own configuration and socket.
- [Terminal adapter](support/handoff.py) forwards interactive input and output, recognizes quota messages and prepares handoff notes. The Blood router selects the replacement.
- [Laya adapter](support/classify.py) hosts the Python inference SDK locally. The private Unix socket carries classification requests. No model server is needed at desktop startup.
- Worktrees and inference files live under `$XDG_DATA_HOME/conspiracy` (default `~/.local/share/conspiracy`). State notifications use `$XDG_STATE_HOME/conspiracy`. Preserve the worktrees when cleaning up model files.
- Run `bin/test` for Blood tests, Git and tmux integration tests, and offscreen keyboard tests on the real window. The automated suite uses fixture agents and a fixture classifier. Run `conspire route` after model installation to check real inference. Set `CONSPIRACY_PROFILE=1 QT_FORCE_STDERR_LOGGING=1` when opening the app to log first-frame time.

The current client targets Omarchy on Linux. The CLI and MCP boundaries can support future companion clients. iOS, Android and macOS apps are outside this release.

Inspired by [Orca](https://github.com/stablyai/orca). The desktop scaffold and portal picker are adapted from Omarchy and [Omacut](https://github.com/omacom/omacut) under the [MIT license](LICENSE).
