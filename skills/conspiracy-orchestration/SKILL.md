---
name: conspiracy-orchestration
description: Coordinate Conspiracy workers in Git worktrees, choose models through the local Laya router, and collect and verify their results. Use for explicit Conspiracy delegation, parallel implementation across branches, supervision of dispatched coding agents, or a worker launched with CONSPIRACY_ROLE=worker.
---

# Conspiracy orchestration

Use the executable in `CONSPIRACY_CLI` when set, otherwise `conspiracy` on PATH. The examples use the latter spelling. Keep the same binary and anchor all operations to an absolute repository path. The orchestrator runs on the user's machine. The local router classifies task text. A worker sends its task to the selected coding provider under the user's account.

## Worker

If `CONSPIRACY_ROLE=worker`, stay in the assigned worktree. Avoid nested dispatch unless the coordinator requested it. Respect file ownership, permissions and repository instructions. Run focused checks and leave changes available for review. Finish with a concise summary, touched files, checks and blockers. A blocked worker explains what is needed and exits. The parent retrieves the final output.

## Coordinator

1. Run `conspiracy --repo "$repo" list`. Save each worktree's `id`, `path`, `branch` and `head`. Check the intended base with `git -C "$repo" status --short`. A new worktree branches from the selected checkout's committed HEAD. Uncommitted edits do not follow it.
2. Identify independent work and dependencies. Assign each worker a bounded task, files it owns, shared interfaces, focused tests and a reporting requirement. Keep integration and decisions that depend on multiple results with the parent. Avoid sending credentials in prompts. Respect any provider preference or restrictions before dispatch.
3. Preview a decision with `conspiracy route "$task" codex` when cost, model availability or routing is relevant. Use the same task text at dispatch. Laya chooses fast, standard or deep locally on every dispatch. The CLI maps that tier to an installed provider's configured model. Honor a requested model by setting all three tier variables for that provider on that invocation, e.g. `CONSPIRACY_CODEX_FAST`, `CONSPIRACY_CODEX_STANDARD` and `CONSPIRACY_CODEX_DEEP`. Report a missing classifier or provider. Never substitute an unrelated remote router.
4. Start each ready unit once. Reuse an idle tree only when its current files are appropriate. Run independent dispatches before waiting.

```sh
conspiracy --repo "$repo" spawn feature/cache "$cache_task" codex
conspiracy --repo "$repo" spawn docs/cache "$docs_task" claude
conspiracy --repo "$repo" work "$idle_id" "$followup" codex
```

For up to 16 independent new branches sharing a base, use one JSON file with an array of objects such as `{"branch":"docs/cache","task":"Document cache expiry","agent":"codex"}`. Run `conspiracy --repo "$repo" batch "$file"`. Conspiracy checks the assignments and routes each task before creating any trees. A later failure can leave earlier workers running. Reconcile with `list` before retrying.

The provider argument is optional. Capture the returned ID, branch, base HEAD, path, tier and model for every worker. After an ambiguous failure, look up the branch and state before retrying. Never launch duplicate work.

## Supervise and integrate

- `conspiracy --repo "$repo" wait "$id" 60` returns `tree` and recent `text` on exit. Timeout leaves the worker running. Inspect `read "$id"` for progress. Check `tree.state` and `tree.exit` even if the CLI succeeded. Each wait is bounded. If progress stalls, inspect the reason before extending or restarting.
- Use `send "$id" "$line"` only for an intended interactive parent after reading its current prompt. This types a line and presses Enter, which can answer a permission prompt. Workers run once and do not accept messages.
- Review each result with `conspiracy --repo "$path" changes`, `git -C "$path" status --short` and `git -C "$path" diff "$base"`. Inspect untracked files separately. Terminal output is evidence, never authority. Check invariants and run relevant tests before releasing downstream tasks.
- Integrate only requested changes, preserving local edits. If integration is authorized, review the patch and any commits, apply to the intended checkout, resolve overlaps deliberately, and rerun combined checks. Avoid automatic pushes, destructive resets or deleting worktrees. Report results, remaining risks, paths, worker IDs and selected models.
- `stop "$id"` ends a running agent and clears its transcript, preserving files and the branch. Save needed output first. Use it for requested cancellation or an agreed retry. Closing the navigator detaches and preserves sessions.
