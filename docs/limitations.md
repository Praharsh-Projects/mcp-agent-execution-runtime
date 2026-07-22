# Limitations

- Subagents are deterministic role-separated components, not autonomous LLM
  processes.
- Session context is bounded local SQLite state, not a distributed memory
  service.
- Traces are local JSONL records, not a hosted Langfuse or OpenTelemetry
  backend.
- The optional adapter targets OpenAI-compatible chat-completions APIs; it does
  not implement provider-specific retry, streaming, proxy, or retention policy.
- CI exercises deterministic SDLC analysis and guarded fake-model responses. It
  does not send repository content to a hosted LLM.
- Test selection is explainable path-token matching, not historical flaky-test
  prediction or full dependency-graph analysis.
- The tool produces review evidence and documentation drafts; it does not post
  pull-request comments, approve merges, deploy code, or demonstrate measured
  productivity gains in a live engineering organization.
- Docker commands are documented and exercised in CI; a local Docker daemon is
  still required for local image validation.
- The execution controls are not a substitute for a hardened production
  sandbox or microVM.
