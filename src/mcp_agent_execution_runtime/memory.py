from __future__ import annotations

import contextlib
import hashlib
import re
import sqlite3
from collections.abc import Iterator
from pathlib import Path

SESSION_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
SECRET_PATTERN = re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|token|password)\s*[:=]\s*([^\s,;]+)")


def redact_secrets(content: str) -> str:
    return SECRET_PATTERN.sub(lambda match: f"{match.group(1)}=[REDACTED]", content)


class ContextStore:
    def __init__(self, database_path: str | Path, max_entries: int = 32) -> None:
        self.database_path = Path(database_path)
        self.max_entries = max_entries
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextlib.contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS memory_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_memory_session ON memory_entries(session_id, id)")

    @staticmethod
    def validate_session_id(session_id: str) -> str:
        if not SESSION_PATTERN.fullmatch(session_id):
            raise ValueError("Session id must contain 1-64 letters, numbers, dots, dashes, or underscores")
        return session_id

    def append(self, session_id: str, role: str, content: str) -> dict[str, str]:
        safe_session = self.validate_session_id(session_id)
        if role not in {"user", "assistant", "system"}:
            raise ValueError("Role must be user, assistant, or system")
        redacted = redact_secrets(content)[:2_000]
        content_hash = hashlib.sha256(redacted.encode("utf-8")).hexdigest()
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO memory_entries(session_id, role, content, content_hash) VALUES (?, ?, ?, ?)",
                (safe_session, role, redacted, content_hash),
            )
            connection.execute(
                """
                DELETE FROM memory_entries
                WHERE session_id = ? AND id NOT IN (
                    SELECT id FROM memory_entries WHERE session_id = ? ORDER BY id DESC LIMIT ?
                )
                """,
                (safe_session, safe_session, self.max_entries),
            )
        return {"session_id": safe_session, "role": role, "content_hash": content_hash}

    def get_context(self, session_id: str, limit: int = 8, max_chars: int = 4_000) -> list[dict[str, str]]:
        safe_session = self.validate_session_id(session_id)
        safe_limit = max(1, min(limit, self.max_entries))
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT role, content, content_hash, created_at
                FROM memory_entries WHERE session_id = ? ORDER BY id DESC LIMIT ?
                """,
                (safe_session, safe_limit),
            ).fetchall()

        result: list[dict[str, str]] = []
        used = 0
        for row in reversed(rows):
            remaining = max_chars - used
            if remaining <= 0:
                break
            content = row["content"][:remaining]
            used += len(content)
            result.append(
                {
                    "role": row["role"],
                    "content": content,
                    "content_hash": row["content_hash"],
                    "created_at": row["created_at"],
                }
            )
        return result

    def delete_session(self, session_id: str) -> int:
        safe_session = self.validate_session_id(session_id)
        with self._connection() as connection:
            cursor = connection.execute("DELETE FROM memory_entries WHERE session_id = ?", (safe_session,))
            return cursor.rowcount
