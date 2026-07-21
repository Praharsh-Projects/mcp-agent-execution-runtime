from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

from .memory import ContextStore
from .sandbox import SandboxExecutor
from .skills import SkillRegistry, default_skill_registry
from .tracing import JsonlTracer


@dataclass(frozen=True)
class WorkflowPlan:
    capability: str
    rationale: str
    payload: str


class PlannerSubagent:
    def __init__(self, skills: SkillRegistry) -> None:
        self.skills = skills

    def plan(self, request: str) -> WorkflowPlan:
        cleaned = request.strip()
        if cleaned.lower().startswith("calculate:"):
            skill = self.skills.get("bounded-calculation")
            return WorkflowPlan(
                skill.capability,
                "Request contains an explicit calculation",
                cleaned.split(":", 1)[1].strip(),
            )
        if cleaned.lower().startswith("recall"):
            skill = self.skills.get("session-recall")
            return WorkflowPlan(skill.capability, "Request asks for bounded session context", cleaned)
        skill = self.skills.get("document-request")
        return WorkflowPlan(skill.capability, "No executable capability is required", cleaned)


class ExecutionSubagent:
    def __init__(self, sandbox: SandboxExecutor, memory: ContextStore) -> None:
        self.sandbox = sandbox
        self.memory = memory

    def execute(self, plan: WorkflowPlan, session_id: str) -> dict[str, Any]:
        if plan.capability == "bounded_python":
            return self.sandbox.execute(plan.payload).to_dict()
        if plan.capability == "memory_lookup":
            return {"status": "ok", "context": self.memory.get_context(session_id)}
        return {"status": "ok", "message": "Request recorded without tool execution", "request": plan.payload[:500]}


class ReviewerSubagent:
    def review(self, plan: WorkflowPlan, execution: dict[str, Any]) -> dict[str, str]:
        status = execution.get("status", "error")
        if status == "ok":
            return {"decision": "approved", "reason": f"{plan.capability} completed within policy"}
        if status in {"denied", "timeout"}:
            return {"decision": "blocked", "reason": f"Execution stopped with policy status {status}"}
        return {"decision": "needs_review", "reason": "Execution returned an error"}


class WorkflowOrchestrator:
    def __init__(self, memory: ContextStore, sandbox: SandboxExecutor, tracer: JsonlTracer) -> None:
        self.memory = memory
        self.sandbox = sandbox
        self.tracer = tracer
        self.skills = default_skill_registry()
        self.planner = PlannerSubagent(self.skills)
        self.executor = ExecutionSubagent(sandbox, memory)
        self.reviewer = ReviewerSubagent()

    def run(self, request: str, session_id: str) -> dict[str, Any]:
        trace_id = self.tracer.new_trace_id()
        self.memory.append(session_id, "user", request)

        started = time.perf_counter_ns()
        plan = self.planner.plan(request)
        self.tracer.record(trace_id, "planner", "ok", request, started, {"capability": plan.capability})

        started = time.perf_counter_ns()
        execution = self.executor.execute(plan, session_id)
        self.tracer.record(
            trace_id,
            "execution",
            str(execution.get("status", "error")),
            plan.payload,
            started,
            {"capability": plan.capability, "policy_nodes": execution.get("policy_nodes")},
        )

        started = time.perf_counter_ns()
        review = self.reviewer.review(plan, execution)
        self.tracer.record(trace_id, "reviewer", review["decision"], request, started, {"reason": review["reason"]})

        summary = {
            "trace_id": trace_id,
            "plan": {"capability": plan.capability, "rationale": plan.rationale},
            "execution": execution,
            "review": review,
        }
        self.memory.append(session_id, "assistant", json.dumps(summary, sort_keys=True))
        summary["context_entries"] = len(self.memory.get_context(session_id))
        return summary
