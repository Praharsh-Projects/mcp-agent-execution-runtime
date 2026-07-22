from __future__ import annotations

import os
from typing import Any

from mcp.server.fastmcp import FastMCP

from .tool_service import DEFAULT_RUNTIME_DIR, RuntimeService

server = FastMCP(
    "MCP Agent Execution Runtime",
    instructions=(
        "Use the workflow tool for role-separated planning, bounded execution, review, session context, and traceable "
        "policy decisions. Python execution accepts expressions only and may return denied or timeout status."
    ),
)


def _service(runtime_dir: str) -> RuntimeService:
    configured = os.environ.get("MCP_AGENT_RUNTIME_HOME", runtime_dir)
    return RuntimeService(configured)


@server.tool()
def run_agent_workflow(
    request: str,
    session_id: str,
    runtime_dir: str = DEFAULT_RUNTIME_DIR,
) -> dict[str, Any]:
    """Run planner, execution, and reviewer subagents with bounded memory and traces."""
    return _service(runtime_dir).run_agent_workflow(request=request, session_id=session_id)


@server.tool()
def run_bounded_python(
    expression: str,
    session_id: str,
    runtime_dir: str = DEFAULT_RUNTIME_DIR,
) -> dict[str, Any]:
    """Evaluate one policy-limited Python expression in an isolated child process."""
    return _service(runtime_dir).run_bounded_python(expression=expression, session_id=session_id)


@server.tool()
def get_session_context(
    session_id: str,
    limit: int = 8,
    runtime_dir: str = DEFAULT_RUNTIME_DIR,
) -> dict[str, Any]:
    """Return bounded, redacted context entries for one validated session namespace."""
    return _service(runtime_dir).get_session_context(session_id=session_id, limit=limit)


@server.tool()
def list_runtime_skills(runtime_dir: str = DEFAULT_RUNTIME_DIR) -> dict[str, Any]:
    """List declarative skills with their mapped capability and risk level."""
    return _service(runtime_dir).list_runtime_skills()


@server.tool()
def review_sdlc_change(
    patch: str,
    context_files: dict[str, str],
    available_tests: list[str],
    objective: str = "Review the change for correctness, test coverage, and documentation impact.",
    context_budget_chars: int = 6_000,
    use_llm: bool = False,
    runtime_dir: str = DEFAULT_RUNTIME_DIR,
) -> dict[str, Any]:
    """Build bounded repository context, map tests, and optionally request an evidence-cited LLM review."""
    return _service(runtime_dir).review_sdlc_change(
        patch=patch,
        context_files=context_files,
        available_tests=available_tests,
        objective=objective,
        context_budget_chars=context_budget_chars,
        use_llm=use_llm,
    )


def main() -> None:
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
