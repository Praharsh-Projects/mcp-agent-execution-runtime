from __future__ import annotations

from pathlib import Path
from typing import Any

from .memory import ContextStore
from .sandbox import SandboxExecutor
from .tracing import JsonlTracer
from .workflow import WorkflowOrchestrator

DEFAULT_RUNTIME_DIR = ".runtime"


class RuntimeService:
    def __init__(self, runtime_dir: str | Path = DEFAULT_RUNTIME_DIR) -> None:
        root = Path(runtime_dir)
        self.memory = ContextStore(root / "context.sqlite")
        self.tracer = JsonlTracer(root / "traces.jsonl")
        self.sandbox = SandboxExecutor()
        self.workflow = WorkflowOrchestrator(self.memory, self.sandbox, self.tracer)

    def run_agent_workflow(self, request: str, session_id: str) -> dict[str, Any]:
        return self.workflow.run(request=request, session_id=session_id)

    def run_bounded_python(self, expression: str, session_id: str) -> dict[str, Any]:
        return self.workflow.run(request=f"calculate: {expression}", session_id=session_id)

    def get_session_context(self, session_id: str, limit: int = 8) -> dict[str, Any]:
        return {"session_id": session_id, "entries": self.memory.get_context(session_id, limit=limit)}

    def list_runtime_skills(self) -> dict[str, Any]:
        return {"skills": self.workflow.skills.list()}
