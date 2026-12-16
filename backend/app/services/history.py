"""History of finished work, kept in SQLite."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any


class HistoryStore:
    """Small, thread-safe store: every call opens its own connection (SQLite in WAL mode)."""

    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn, conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute(
                """CREATE TABLE IF NOT EXISTS history (
                       id TEXT PRIMARY KEY,
                       kind TEXT NOT NULL CHECK (kind IN ('stt', 'tts')),
                       created_at TEXT NOT NULL,
                       data TEXT NOT NULL
                   )"""
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_history_created ON history (created_at DESC)")

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _row(row: sqlite3.Row) -> dict[str, Any]:
        return {"id": row["id"], "kind": row["kind"], "created_at": row["created_at"], "data": json.loads(row["data"])}

    def add(self, item_id: str, kind: str, created_at: str, data: dict[str, Any]) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT OR REPLACE INTO history (id, kind, created_at, data) VALUES (?, ?, ?, ?)",
                (item_id, kind, created_at, json.dumps(data, ensure_ascii=False)),
            )

    def list(self, kind: str | None, limit: int, offset: int) -> tuple[list[dict[str, Any]], int]:
        where, params = ("WHERE kind = ?", [kind]) if kind else ("", [])
        with closing(self._connect()) as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM history {where}", params).fetchone()[0]
            rows = conn.execute(
                f"SELECT * FROM history {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
                [*params, limit, offset],
            ).fetchall()
        return [self._row(row) for row in rows], int(total)

    def get(self, item_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT * FROM history WHERE id = ?", (item_id,)).fetchone()
        return self._row(row) if row else None

    def delete(self, item_id: str) -> bool:
        with closing(self._connect()) as conn, conn:
            return conn.execute("DELETE FROM history WHERE id = ?", (item_id,)).rowcount > 0
