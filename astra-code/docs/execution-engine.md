# AI Execution Engine & Tool Runtime

The execution engine is the runtime path for AI agents. Agents create tasks, the task manager queues and runs steps, and each step is executed by the unified tool runtime. LLMs never edit files directly.

## Task manager

Tasks track UUID, name, description, agent, workspace, status, progress, timing, parent/child task IDs, retry count, logs, errors, result, and priority. Supported states are queued, running, waiting, succeeded, failed, cancelled, and paused.

## Permission system

`PermissionService` supports read-only, ask-first, trusted-workspace, and full-access modes. It validates workspace paths, blocks workspace escapes, rejects known dangerous shell commands, and marks destructive operations, package installs, git pushes, git resets, and recursive deletes as approval-sensitive.

## Tool runtime

Every runtime tool implements `validate`, `execute`, `rollback`, and `serialize`. Initial tools include read, write, edit, delete, create folder, delete folder, copy, move, terminal, Docker, and aliases for shell, Python, git, search, and rename.

## Rollback and diffs

Mutating tools capture before/after snapshots. The diff engine generates unified and side-by-side diffs. Rollback replays snapshots in reverse task order to restore files and folders when possible.

## Terminal and Docker

The terminal tool executes validated commands in the workspace and captures stdout, stderr, timeout failures, and exit codes. Docker execution mounts the workspace into a container with configurable network access and timeout.

## API and WebSockets

REST endpoints expose task creation, listing, detail, cancellation, retry, logs, diffs, and rollback. `/ws/tasks` streams task/log snapshots; `/ws/terminal` remains reserved for terminal stream integration.
