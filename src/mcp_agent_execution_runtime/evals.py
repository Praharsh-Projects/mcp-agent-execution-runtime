from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .sandbox import SandboxExecutor


@dataclass(frozen=True)
class EvalSummary:
    cases: int
    passed: int
    score: float
    quality_gate: str
    results: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_cases(path: str | Path) -> list[dict[str, Any]]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run_cases(cases: list[dict[str, Any]], executor: SandboxExecutor | None = None) -> EvalSummary:
    runtime = executor or SandboxExecutor()
    results: list[dict[str, Any]] = []
    for case in cases:
        result = runtime.execute(case["expression"])
        checks = {"status": result.status == case["expected_status"]}
        if "expected_value" in case:
            checks["value"] = result.value == case["expected_value"]
        passed = all(checks.values())
        results.append(
            {
                "id": case["id"],
                "status": result.status,
                "checks": checks,
                "passed": passed,
            }
        )

    passed_count = sum(1 for result in results if result["passed"])
    score = passed_count / len(results) if results else 0.0
    return EvalSummary(len(results), passed_count, score, "pass" if score == 1.0 else "fail", results)


def write_reports(summary: EvalSummary, report_dir: str | Path) -> None:
    output_dir = Path(report_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "runtime_eval_report.json").write_text(
        json.dumps(summary.to_dict(), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# MCP Agent Runtime Evaluation",
        "",
        f"- cases: {summary.cases}",
        f"- passed: {summary.passed}",
        f"- score: {summary.score:.2f}",
        f"- quality_gate: {summary.quality_gate}",
        "",
        "| id | observed status | passed |",
        "|---|---|---:|",
    ]
    for result in summary.results:
        lines.append(f"| {result['id']} | {result['status']} | {result['passed']} |")
    (output_dir / "runtime_eval_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
