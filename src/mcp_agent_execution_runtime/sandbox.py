from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any

from .policy import PolicyViolation, validate_expression

CHILD_RUNNER = r"""
import json
import sys

SAFE_BUILTINS = {
    "abs": abs,
    "all": all,
    "any": any,
    "dict": dict,
    "len": len,
    "list": list,
    "max": max,
    "min": min,
    "range": range,
    "round": round,
    "set": set,
    "sorted": sorted,
    "sum": sum,
    "tuple": tuple,
}

def json_safe(value):
    if isinstance(value, range):
        return list(value)
    if isinstance(value, set):
        return sorted(value, key=repr)
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return repr(value)

payload = json.loads(sys.stdin.read())
result = eval(payload["expression"], {"__builtins__": SAFE_BUILTINS}, {})
sys.stdout.write(json.dumps({"value": json_safe(result)}, separators=(",", ":")))
"""


@dataclass(frozen=True)
class ExecutionResult:
    status: str
    value: Any | None
    error: str | None
    duration_ms: float
    policy_nodes: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _posix_limits() -> Callable[[], None] | None:
    if os.name != "posix":
        return None

    def apply_limits() -> None:
        import resource

        memory = 256 * 1024 * 1024
        limits = [
            (resource.RLIMIT_CPU, (1, 1)),
            (resource.RLIMIT_AS, (memory, memory)),
            (resource.RLIMIT_FSIZE, (1_048_576, 1_048_576)),
            (resource.RLIMIT_NOFILE, (16, 16)),
        ]
        for resource_kind, configured_limit in limits:
            try:
                resource.setrlimit(resource_kind, configured_limit)
            except (OSError, ValueError):
                # Kernel support and inherited hard limits vary by POSIX host.
                # The AST policy, isolated interpreter, timeout, and output cap
                # remain mandatory even when one optional kernel limit is absent.
                continue

    return apply_limits


class SandboxExecutor:
    def __init__(self, timeout_seconds: float = 1.0, output_limit: int = 8_192) -> None:
        self.timeout_seconds = timeout_seconds
        self.output_limit = output_limit

    def execute(self, expression: str) -> ExecutionResult:
        started = time.perf_counter()
        try:
            validated = validate_expression(expression)
        except PolicyViolation as exc:
            return ExecutionResult(
                status="denied",
                value=None,
                error=str(exc),
                duration_ms=round((time.perf_counter() - started) * 1_000, 3),
                policy_nodes=0,
            )

        try:
            with tempfile.TemporaryDirectory(prefix="agent-runtime-") as directory:
                completed = subprocess.run(
                    [sys.executable, "-I", "-S", "-c", CHILD_RUNNER],
                    input=json.dumps({"expression": validated.source}),
                    text=True,
                    capture_output=True,
                    timeout=self.timeout_seconds,
                    cwd=directory,
                    env={"PYTHONIOENCODING": "utf-8", "PATH": os.defpath},
                    preexec_fn=_posix_limits(),
                    check=False,
                )
        except subprocess.TimeoutExpired:
            return ExecutionResult(
                status="timeout",
                value=None,
                error="Execution exceeded the configured timeout",
                duration_ms=round((time.perf_counter() - started) * 1_000, 3),
                policy_nodes=validated.node_count,
            )

        duration_ms = round((time.perf_counter() - started) * 1_000, 3)
        if completed.returncode != 0:
            error = completed.stderr.strip().splitlines()[-1] if completed.stderr.strip() else "Child execution failed"
            return ExecutionResult("error", None, error[:500], duration_ms, validated.node_count)
        if len(completed.stdout.encode("utf-8")) > self.output_limit:
            return ExecutionResult(
                "denied",
                None,
                "Output exceeds the configured limit",
                duration_ms,
                validated.node_count,
            )

        try:
            value = json.loads(completed.stdout)["value"]
        except (json.JSONDecodeError, KeyError) as exc:
            return ExecutionResult("error", None, f"Invalid child result: {exc}", duration_ms, validated.node_count)
        return ExecutionResult("ok", value, None, duration_ms, validated.node_count)
