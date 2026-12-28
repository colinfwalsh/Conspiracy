# Conspiracy

![Conspiracy showing a parent terminal beside five Git worktrees](docs/navigator.png)

Conspiracy is a keyboard-driven agent navigator for Omarchy. Select a Git worktree to see its live terminal, switch to **Changes** to review the checkout, or press **Ctrl+T** for a shell in the same directory. The screenshot shows a disposable project with simulated agent output.

## First run

Open **Conspiracy** in the Omarchy launcher or run `conspiracy open /path/to/repo`. Without a path, the app tries the current directory, then the last repository. Use **Ctrl+O** to choose another. Launch Codex or Claude Code with **Enter**. Each worktree gets one Conspiracy session. Returning to it reattaches to that session.

**Ctrl+D** dispatches a one-shot worker. Give it a task and a new branch name. Conspiracy branches from the selected checkout's committed HEAD and runs the worker there. Unsaved and uncommitted changes stay in the original tree. You can also dispatch into an idle existing checkout. **Ctrl+N** creates just the checkout.

Running, finished, failed and idle sessions have distinct indicators. Hover a row for its path and state. Closing the window detaches. **Stop** terminates the selected agent and discards terminal history after confirmation. **Clear** removes an exited session. Both preserve the worktree and branch. A reboot ends tmux sessions. Git worktrees remain discoverable.

## Install from source

Use Linux with [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25), Clang, CMake, Qt 6, Git, tmux and libvterm. For example, on Omarchy with the Blood compiler installed under `~/.blood`, install any missing dependencies and build with the following commands.

```sh
omarchy-pkg-add base-devel clang cmake qt6-base qt6-declarative qt6-wayland qt6-svg git tmux libvterm python uv
bin/test
cmake --install build --prefix "$HOME/.local"
conspiracy setup-laya
conspiracy skill install codex
conspiracy skill install claude
```

The launcher needs `~/.local/bin` on PATH. Use an installed and authenticated `codex` or `claude` CLI. The app uses your existing Omarchy provider dispatchers. Only install the skills for the providers you use. The installer refuses to overwrite different skill contents. Reopen the agent after installing.

Interactive parents use the provider's normal model and permission settings. Codex workers run `codex exec --sandbox workspace-write`. Claude workers use `claude --print --permission-mode acceptEdits`. Dispatch authorizes the worker to edit its checkout and may use your provider subscription. Git worktrees share repository metadata, configuration and machine access. Use trusted repositories and review worker output before integration.

## Keys

| Keys | Action |
| --- | --- |
| Ctrl+O | Open a repository |
| Ctrl+K | Search branches, agents and models |
| Alt+↑ / Alt+↓ | Switch worktrees |
| Enter | Launch the chosen parent in an idle worktree |
| Ctrl+N | Create a worktree |
| Ctrl+D | Dispatch a worker |
| Ctrl+Enter | Submit from the task field |
| Ctrl+T | Launch the desktop terminal in the selected worktree |
| Ctrl+G | Toggle agent and uncommitted changes |
| Ctrl+R | Refresh worktrees and the visible diff |
| Ctrl+Shift+C / Ctrl+Shift+V | Copy a mouse selection or paste |
| F1 / Ctrl+? | Show shortcuts |
| Ctrl+W / Ctrl+Q | Close the window |

The app follows Omarchy's theme, rounding, text size and language. English, Danish and Arabic are included. Provider output and CLI diagnostics keep their own language.

## Routing

The CPU classifier uses the [Laya classic English checkpoint](https://huggingface.co/convaiinnovations/laya). `setup-laya` uses uv to create a private Python environment and downloads pinned weights with a checksum check. Allow about 2 GB for the installation plus download caches. The first request starts an offline process that exits after five minutes of inactivity. The window can open and run parents without loading it.

```sh
conspiracy route 'Correct a typo in the README' codex
conspiracy route 'Redesign search ranking and migrate the index' claude
```

The classifier chooses one of three tiers. Blood maps that tier to a provider model. Routing is local. Dispatch sends the full task to the chosen agent. Put the important requirements first because the English encoder has a 512-token context. The classifier may misjudge a task, and model access depends on your account. Routing fails visibly if Laya is unavailable.

| Tier | Codex | Claude Code |
| --- | --- | --- |
| fast | gpt-6-luna | haiku |
| standard | gpt-6.2-sol | sonnet |
| deep | gpt-6.3-astra | opus |

Override a mapping with `CONSPIRACY_CODEX_FAST`, `CONSPIRACY_CODEX_STANDARD`, `CONSPIRACY_CODEX_DEEP`, or the equivalent `CONSPIRACY_CLAUDE_*` variable in the launching environment. If omitted, the provider defaults to Codex when installed, then Claude. A model flag from the classifier cannot change the provider or supply a command.

## Orchestration

The bundled [orchestration skill](skills/conspiracy-orchestration/SKILL.md) teaches a parent to assign independent work, wait for results, review the actual patches and test the combined change. Try asking a parent to “Use Conspiracy to split the parser tests and the documentation into separate worktrees. Report the results before integrating.”

The CLI emits JSON by default. Put global options before the command. Copy IDs from `list` or from the dispatch result. Commands below illustrate a single worker with `jq` extracting its ID.

```sh
repo=$(git rev-parse --show-toplevel)
conspiracy --repo "$repo" list
worker=$(conspiracy --repo "$repo" spawn tests/cache 'Add cache expiry tests and run them' codex)
id=$(printf '%s' "$worker" | jq -r .id)
path=$(printf '%s' "$worker" | jq -r .path)
conspiracy --repo "$repo" read "$id"
conspiracy --repo "$repo" wait "$id" 120
conspiracy --repo "$path" changes
```

`wait` blocks on Linux file events. A timeout leaves the session intact. Check `tree.state` and `tree.exit` in the returned report. An exited worker may have failed. `read` includes the visible screen and up to 200 earlier lines. `changes` includes Git status, untracked names and up to 256 KiB of tracked diff. Check committed changes with Git separately.

Use `start ID [AGENT]` for a parent, `work ID TASK [AGENT]` for an idle tree, `send ID TEXT` for one line to a running parent and `stop ID` to discard a session. Sending a line presses Enter and can answer an approval prompt. Inspect the current screen first. Prompts can be visible to local process inspection and terminal history. Keep secrets out of them.

### Parallel dispatch

Run `conspiracy batch jobs.json` with up to 16 independent assignments. Each new branch starts at the same commit. The returned array preserves assignment order.

```json
[
  {"branch":"tests/search","task":"Cover empty queries and Unicode input. Run the parser tests.","agent":"codex"},
  {"branch":"docs/search","task":"Document query syntax with two examples.","agent":"claude"}
]
```

Conspiracy checks the assignments and classifies all tasks before creating worktrees. Git operations and launches can still fail midway. Inspect `list` before retrying. A batch never merges branches. Start dependent work after reviewing and integrating prerequisites.

## NVIDIA NOCA

Conspiracy provides an opt-in stdio MCP server for [NOCA's host relay](https://github.com/NVIDIA/NOCA/blob/main/docs/mcp-support.md). It opens no network listener. Install and configure NOCA separately on the host managing your isolated sandbox. Register as the same user that runs Conspiracy, with the intended repository fixed in the command.

```sh
repo=$(git rev-parse --show-toplevel)
noca mcp add conspiracy --execution-host host --command "$(command -v conspiracy)" \
  --summary 'Inspect Conspiracy sessions and read recent terminal output' \
  -- --repo "$repo" mcp
noca mcp check conspiracy
```

The default tools are `sessions` and `read`. Read access exposes terminal content across the configured repository. For input, choose the exact parent ID from `conspiracy list` and explicitly register it with `--control`. Replace `$id` and `$target` with the desired worktree ID and existing NOCA sandbox.

```sh
noca mcp add conspiracy --replace --execution-host host --command "$(command -v conspiracy)" \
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
- [Laya adapter](support/classify.py) hosts the Python inference SDK locally. The private Unix socket carries classification requests. No model server is needed at desktop startup.
- Worktrees and inference files live under `$XDG_DATA_HOME/conspiracy` (default `~/.local/share/conspiracy`). State notifications use `$XDG_STATE_HOME/conspiracy`. Preserve the worktrees when cleaning up model files.
- Run `bin/test` for Blood tests, Git and tmux integration tests, and offscreen keyboard tests on the real window. The automated suite uses fixture agents and a fixture classifier. Run `conspiracy route` after model installation to check real inference. Set `CONSPIRACY_PROFILE=1 QT_FORCE_STDERR_LOGGING=1` when opening the app to log first-frame time.

The current client targets Omarchy on Linux. The CLI and MCP boundaries can support future companion clients. iOS, Android and macOS apps are outside this release.

Inspired by [Orca](https://github.com/stablyai/orca). The desktop scaffold and portal picker are adapted from Omarchy and [Omacut](https://github.com/omacom/omacut) under the [MIT license](LICENSE).
