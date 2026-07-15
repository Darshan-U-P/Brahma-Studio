# Autonomous Multi-Agent Orchestration Engine

The orchestration engine turns Brahma Studio into a Planner-led autonomous software engineering system. It extends repository intelligence and the execution engine rather than replacing them.

## Architecture

`OrchestratorService` receives a user goal, creates a hierarchical DAG with `PlanningEngine`, retrieves bounded repository context, renders agent-specific prompts, invokes specialist agents, runs tool steps through `TaskManager`, observes results, retries failures, and emits timeline events.

## Agent design

Agents follow a shared lifecycle: receive a goal, retrieve repository context, receive project memory hooks, render a prompt, produce a structured decision, execute approved tool steps through the runtime, observe results, validate outcomes, retry or escalate, and return structured output.

## Planning engine

Plans are stored as DAGs. Nodes include agent role, dependencies, priority, status, retry count, task ID, result, and expected writes. Dependency ordering enables parallel execution for safe independent nodes. Conflict detection prevents overlapping writes from running concurrently.

## Reflection and recovery

After tool execution, the orchestrator records validation and error timeline events. Failed nodes are retried up to a bounded maximum. Exhausted nodes create or route to debugger work for correction planning.

## Context budgeting

The context budgeter estimates tokens, ranks retrieved files from repository intelligence, and selects only the smallest relevant context window. It never sends an entire repository to an LLM.

## Approval workflow

The orchestrator detects approval-sensitive actions such as git push, hard reset, package installs, destructive migrations, database migrations, and recursive deletes. Plans pause in `waiting_approval` until a human resolves the approval request.

## Validation pipeline

Testing nodes run configured validation commands through the existing terminal runtime. Node projects use `npm run lint --if-present` and `npm test --if-present`; Python projects use `python -m pytest -q` when project configuration is present.

## Timeline and API

Timeline events record plan creation, agent starts, decisions, tool calls, validation, retries, approval requests, errors, and completion summaries. REST endpoints expose plan creation, pause, resume, cancel, status, timeline, and approvals. WebSockets stream orchestration snapshots.
