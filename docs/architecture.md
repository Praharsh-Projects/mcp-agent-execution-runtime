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

## SDLC review flow

1. An MCP client supplies a unified diff, a bounded set of repository snippets,
   available test paths, and an objective.
2. The SDLC service validates relative paths and size limits, extracts changed
   paths, and computes transparent risk signals.
3. Changed-path tokens rank repository context and candidate tests. Context is
   clipped to the requested budget and labeled with provenance IDs.
4. The deterministic result includes selected tests and a documentation draft.
5. If explicitly enabled, an OpenAI-compatible model receives the bounded
   packet. Its JSON response is accepted only when every issue cites an included
   evidence ID; invalid or unavailable output falls back without model findings.
6. The service marks human review as required and writes a hash-only trace.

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
- `sdlc_review.py`: builds bounded change context, risk signals, test mappings,
  documentation drafts, and guarded optional model reviews.
- `sdlc_evals.py`: runs deterministic SDLC review cases and writes quality-gate
  reports.
- `mcp_server.py`: exposes shared service functions through the official MCP
  Python SDK.

## Design choices

- Deterministic subagents keep routing and review behavior inspectable.
- Shared tool-service functions prevent MCP and CLI behavior from drifting.
- SQLite provides explicit session boundaries without external infrastructure.
- Hash-only traces reduce accidental prompt and secret retention.
- The expression-only policy makes the allowed capability smaller than a
  general Python execution service.
- Rule-based change analysis remains available when a model is not configured,
  times out, or returns unsupported evidence.
