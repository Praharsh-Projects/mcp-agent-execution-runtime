from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from mcp_agent_execution_runtime.evals import load_cases, run_cases
from mcp_agent_execution_runtime.memory import ContextStore
from mcp_agent_execution_runtime.policy import PolicyViolation, validate_expression
from mcp_agent_execution_runtime.sandbox import SandboxExecutor
from mcp_agent_execution_runtime.tool_service import RuntimeService
from mcp_agent_execution_runtime.tracing import JsonlTracer


class RuntimeTest(unittest.TestCase):
    def test_policy_allows_bounded_expression(self) -> None:
        validated = validate_expression("sum([1, 2, 3])")
        self.assertGreater(validated.node_count, 0)

    def test_policy_denies_imports_and_attributes(self) -> None:
        with self.assertRaises(PolicyViolation):
            validate_expression("__import__('os')")
        with self.assertRaises(PolicyViolation):
            validate_expression("(1).__class__")

    def test_sandbox_returns_json_safe_value(self) -> None:
        result = SandboxExecutor().execute("sorted(set([3, 1, 3, 2]))")
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.value, [1, 2, 3])

    def test_sandbox_enforces_timeout(self) -> None:
        result = SandboxExecutor(timeout_seconds=0.001).execute("sum(range(1000000))")
        self.assertEqual(result.status, "timeout")

    def test_context_is_namespaced_bounded_and_redacted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = ContextStore(Path(directory) / "context.sqlite", max_entries=2)
            store.append("alpha", "user", "first")
            store.append("alpha", "user", "token=secret-value")
            store.append("alpha", "assistant", "third")
            store.append("beta", "user", "isolated")
            alpha = store.get_context("alpha")
            beta = store.get_context("beta")
        self.assertEqual(len(alpha), 2)
        self.assertIn("[REDACTED]", alpha[0]["content"])
        self.assertEqual(beta[0]["content"], "isolated")

    def test_trace_hashes_inputs_and_redacts_sensitive_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "traces.jsonl"
            tracer = JsonlTracer(path)
            tracer.record("trace", "tool", "ok", "raw secret prompt", 0, {"api_key": "secret"})
            record = json.loads(path.read_text(encoding="utf-8"))
        self.assertNotIn("raw secret prompt", json.dumps(record))
        self.assertEqual(record["metadata"]["api_key"], "[REDACTED]")

    def test_workflow_coordinates_subagents_and_memory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            service = RuntimeService(directory)
            result = service.run_agent_workflow("calculate: 6 * 7", "session-a")
            context = service.get_session_context("session-a")
        self.assertEqual(result["execution"]["value"], 42)
        self.assertEqual(result["review"]["decision"], "approved")
        self.assertEqual(len(context["entries"]), 2)

    def test_workflow_records_policy_denial(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            service = RuntimeService(directory)
            result = service.run_agent_workflow("calculate: __import__('os')", "session-a")
        self.assertEqual(result["execution"]["status"], "denied")
        self.assertEqual(result["review"]["decision"], "blocked")

    def test_skill_registry_is_declarative_and_unique(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            skills = RuntimeService(directory).list_runtime_skills()["skills"]
        self.assertEqual(
            {skill["name"] for skill in skills},
            {"bounded-calculation", "session-recall", "document-request", "sdlc-change-review"},
        )
        self.assertEqual(
            next(skill for skill in skills if skill["name"] == "bounded-calculation")["risk_level"],
            "restricted",
        )

    def test_eval_cases_pass_quality_gate(self) -> None:
        cases_path = Path(__file__).parents[1] / "evals" / "runtime_cases.json"
        summary = run_cases(load_cases(cases_path))
        self.assertEqual(summary.cases, 4)
        self.assertEqual(summary.passed, 4)
        self.assertEqual(summary.quality_gate, "pass")


if __name__ == "__main__":
    unittest.main()
