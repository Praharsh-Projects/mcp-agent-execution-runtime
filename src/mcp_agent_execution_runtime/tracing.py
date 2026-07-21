from __future__ import annotations

import hashlib
import json
import threading
import time
import uuid
from pathlib import Path
from typing import Any

SENSITIVE_KEYS = {"api_key", "access_token", "token", "password", "secret"}


def _safe_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    safe: dict[str, Any] = {}
    for key, value in (metadata or {}).items():
        if any(fragment in key.lower() for fragment in SENSITIVE_KEYS):
            safe[key] = "[REDACTED]"
        elif value is None or isinstance(value, (str, int, float, bool)):
            safe[key] = value
        else:
            safe[key] = repr(value)[:200]
    return safe


class JsonlTracer:
    def __init__(self, trace_path: str | Path) -> None:
        self.trace_path = Path(trace_path)
        self.trace_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    @staticmethod
    def new_trace_id() -> str:
        return uuid.uuid4().hex

    def record(
        self,
        trace_id: str,
        event: str,
        status: str,
        input_data: str,
        started_ns: int,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        record = {
            "trace_id": trace_id,
            "event": event,
            "status": status,
            "input_sha256": hashlib.sha256(input_data.encode("utf-8")).hexdigest(),
            "duration_ms": round((time.perf_counter_ns() - started_ns) / 1_000_000, 3),
            "recorded_at_ns": time.time_ns(),
            "metadata": _safe_metadata(metadata),
        }
        with self._lock, self.trace_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
        return record
