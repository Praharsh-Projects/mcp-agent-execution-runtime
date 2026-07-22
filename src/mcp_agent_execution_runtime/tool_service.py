from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from .memory import ContextStore
from .sandbox import SandboxExecutor
from .sdlc_review import SdlcReviewError, SdlcReviewService, openai_compatible_model_from_env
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
        self.sdlc_review = SdlcReviewService()

    def run_agent_workflow(self, request: str, session_id: str) -> dict[str, Any]:
        return self.workflow.run(request=request, session_id=session_id)

    def run_bounded_python(self, expression: str, session_id: str) -> dict[str, Any]:
        return self.workflow.run(request=f"calculate: {expression}", session_id=session_id)

    def get_session_context(self, session_id: str, limit: int = 8) -> dict[str, Any]:
        return {"session_id": session_id, "entries": self.memory.get_context(session_id, limit=limit)}

    def list_runtime_skills(self) -> dict[str, Any]:
        return {"skills": self.workflow.skills.list()}

    def review_sdlc_change(
        self,
        patch: str,
        context_files: dict[str, str],
        available_tests: list[str],
        objective: str,
        context_budget_chars: int,
        use_llm: bool,
    ) -> dict[str, Any]:
        started_ns = time.perf_counter_ns()
        trace_id = self.tracer.new_trace_id()
        model_configuration_unavailable = False
        try:
            model = openai_compatible_model_from_env() if use_llm else None
        except SdlcReviewError:
            model = None
            model_configuration_unavailable = True
        try:
            result = self.sdlc_review.review_change(
                patch=patch,
                context_files=context_files,
                available_tests=available_tests,
                objective=objective,
                context_budget_chars=context_budget_chars,
                model=model,
            )
        except SdlcReviewError:
            self.tracer.record(trace_id, "sdlc_review", "denied", patch, started_ns)
            raise
        if model_configuration_unavailable:
            result["model"]["status"] = "fallback"
            result["guardrail_events"].append("model_configuration_unavailable")
        result["trace_id"] = trace_id
        self.tracer.record(
            trace_id,
            "sdlc_review",
            "ok",
            patch,
            started_ns,
            {
                "changed_files": len(result["changed_files"]),
                "selected_tests": len(result["selected_tests"]),
                "model_status": result["model"]["status"],
            },
        )
        return result
