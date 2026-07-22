from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .sdlc_review import SdlcReviewService


@dataclass(frozen=True)
class SdlcEvalSummary:
    cases: int
    passed: int
    score: float
    quality_gate: str
    results: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_sdlc_cases(path: str | Path) -> list[dict[str, Any]]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run_sdlc_cases(cases: list[dict[str, Any]]) -> SdlcEvalSummary:
    service = SdlcReviewService()
    results: list[dict[str, Any]] = []
    for case in cases:
        review = service.review_change(
            patch=case["patch"],
            context_files=case.get("context_files", {}),
            available_tests=case.get("available_tests", []),
        )
        checks = {
            "risks": set(case.get("expected_risks", [])).issubset(review["risk_signals"]),
            "tests": set(case.get("expected_tests", [])).issubset(review["selected_tests"]),
            "human_review": review["human_review_required"] is True,
            "bounded_context": review["context"]["used_chars"] <= review["context"]["budget_chars"],
        }
        results.append({"id": case["id"], "checks": checks, "passed": all(checks.values())})
    passed = sum(1 for result in results if result["passed"])
    score = passed / len(results) if results else 0.0
    return SdlcEvalSummary(len(results), passed, score, "pass" if score == 1.0 else "fail", results)


def write_sdlc_reports(summary: SdlcEvalSummary, report_dir: str | Path) -> None:
    output = Path(report_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / "sdlc_eval_report.json").write_text(
        json.dumps(summary.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    lines = [
        "# MCP SDLC Review Evaluation",
        "",
        f"- cases: {summary.cases}",
        f"- passed: {summary.passed}",
        f"- score: {summary.score:.2f}",
        f"- quality_gate: {summary.quality_gate}",
    ]
    (output / "sdlc_eval_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
