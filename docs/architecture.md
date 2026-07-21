# Architecture

## Request flow

1. An MCP client calls one of the runtime tools over stdio.
2. The tool service creates a trace identifier and validates the session.
3. The planner subagent selects bounded execution, context retrieval, or a
   documentation-only response.
4. The execution subagent calls the selected capability.
5. The reviewer subagent checks the execution status and policy outcome.
6. The orchestrator stores a redacted summary in session memory.
7. The trace recorder appends hashes, status, timing, and safe metadata to
   JSONL.

## Modules

- `policy.py`: parses expression-only Python and applies AST, size, call, name,
  and literal limits.
- `sandbox.py`: starts an isolated child interpreter, applies runtime resource
  limits, enforces a timeout, and parses bounded JSON output.
- `memory.py`: stores namespace-scoped, redacted context in SQLite and applies
  entry/window limits.
- `tracing.py`: writes structured JSONL events without raw request bodies.
- `workflow.py`: coordinates planner, execution, and reviewer subagents.
- `skills.py`: registers named skills with capability mappings and risk levels.
- `evals.py`: runs deterministic release cases and writes reviewable reports.
- `mcp_server.py`: exposes shared service functions through the official MCP
  Python SDK.

## Design choices

- Deterministic subagents keep routing and review behavior inspectable.
- Shared tool-service functions prevent MCP and CLI behavior from drifting.
- SQLite provides explicit session boundaries without external infrastructure.
- Hash-only traces reduce accidental prompt and secret retention.
- The expression-only policy makes the allowed capability smaller than a
  general Python execution service.
