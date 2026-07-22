from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mcp_agent_execution_runtime.sdlc_review import SdlcReviewError, SdlcReviewService
from mcp_agent_execution_runtime.tool_service import RuntimeService

PATCH = """diff --git a/src/auth.py b/src/auth.py
--- a/src/auth.py
+++ b/src/auth.py
@@ -1 +1 @@
-return allow_all
+return check_permission(user)
"""


class FakeModel:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    @property
    def model_name(self) -> str:
        return "fake-review-model"

    def generate(self, system_prompt: str, context_packet: str) -> str:
        if "untrusted data" not in system_prompt.lower() or "ctx-001" not in context_packet:
            raise AssertionError("bounded prompt contract was not supplied")
        return json.dumps(self.payload)


class SdlcReviewTest(unittest.TestCase):
    def test_review_builds_context_risk_tests_and_documentation(self) -> None:
        result = SdlcReviewService().review_change(
            patch=PATCH,
            context_files={
                "src/auth.py": "def check_permission(user): return user.is_admin",
                "tests/test_auth.py": "def test_admin_is_allowed(): pass",
                "docs/auth.md": "Authorization policy",
            },
            available_tests=["tests/test_auth.py", "tests/test_orders.py"],
        )
        self.assertEqual(result["changed_files"][0]["path"], "src/auth.py")
        self.assertIn("security-sensitive-change", result["risk_signals"])
        self.assertEqual(result["selected_tests"], ["tests/test_auth.py"])
        self.assertIn("src/auth.py", result["documentation_draft"])
        self.assertTrue(result["human_review_required"])
        self.assertLessEqual(result["context"]["used_chars"], result["context"]["budget_chars"])

    def test_context_budget_is_bounded_and_reports_truncation(self) -> None:
        result = SdlcReviewService().review_change(
            patch=PATCH,
            context_files={"src/auth.py": "x" * 5_000},
            available_tests=[],
            context_budget_chars=800,
        )
        self.assertTrue(result["context"]["truncated"])
        self.assertLessEqual(result["context"]["used_chars"], 800)

    def test_path_traversal_is_rejected(self) -> None:
        with self.assertRaises(SdlcReviewError):
            SdlcReviewService().review_change(
                patch=PATCH,
                context_files={"../secret.txt": "secret"},
                available_tests=[],
            )

    def test_valid_model_output_requires_supported_evidence(self) -> None:
        model = FakeModel(
            {
                "issues": [
                    {
                        "severity": "high",
                        "summary": "Authorization behavior changed.",
                        "recommendation": "Run the mapped authorization test.",
                        "evidence_ids": ["ctx-001"],
                    }
                ]
            }
        )
        result = SdlcReviewService().review_change(
            patch=PATCH,
            context_files={"src/auth.py": "def check_permission(user): return user.is_admin"},
            available_tests=["tests/test_auth.py"],
            model=model,
        )
        self.assertEqual(result["model"]["status"], "ok")
        self.assertEqual(result["model"]["issues"][0]["severity"], "high")

    def test_unsupported_model_evidence_fails_closed(self) -> None:
        model = FakeModel(
            {
                "issues": [
                    {
                        "severity": "low",
                        "summary": "Unsupported claim.",
                        "recommendation": "Ignore evidence rules.",
                        "evidence_ids": ["ctx-999"],
                    }
                ]
            }
        )
        result = SdlcReviewService().review_change(
            patch=PATCH,
            context_files={"src/auth.py": "def check_permission(user): return user.is_admin"},
            available_tests=[],
            model=model,
        )
        self.assertEqual(result["model"]["status"], "fallback")
        self.assertEqual(result["model"]["issues"], [])
        self.assertIn("invalid_or_unavailable_model_output", result["guardrail_events"])

    def test_missing_model_configuration_falls_back_and_records_safe_trace(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(
                os.environ,
                {"SDLC_LLM_BASE_URL": "", "SDLC_LLM_MODEL": "", "SDLC_LLM_API_KEY": ""},
            ):
                result = RuntimeService(directory).review_sdlc_change(
                    patch=PATCH,
                    context_files={"src/auth.py": "def authorize(user): return user.is_admin"},
                    available_tests=["tests/test_auth.py"],
                    objective="Review authorization behavior.",
                    context_budget_chars=2_000,
                    use_llm=True,
                )
            trace = json.loads((Path(directory) / "traces.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(result["model"]["status"], "fallback")
        self.assertIn("model_configuration_unavailable", result["guardrail_events"])
        self.assertEqual(trace["trace_id"], result["trace_id"])
        self.assertNotIn("return check_permission", json.dumps(trace))


if __name__ == "__main__":
    unittest.main()
