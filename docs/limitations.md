# Limitations

- Subagents are deterministic role-separated components, not autonomous LLM
  processes.
- Session context is bounded local SQLite state, not a distributed memory
  service.
- Traces are local JSONL records, not a hosted Langfuse or OpenTelemetry
  backend.
- The project does not integrate LiteLLM, OpenRouter, or a live model provider.
- Docker commands are documented and exercised in CI; a local Docker daemon is
  still required for local image validation.
- The execution controls are not a substitute for a hardened production
  sandbox or microVM.
