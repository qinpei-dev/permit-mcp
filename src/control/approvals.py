"""SQLite-backed approvals and audit log shared by the MCP server and reviewer CLI."""

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .chain import ControlResult
from .models import ActionProposal, ControlDecision, PolicyResult


class ApprovalStore:
    """Every state change is one conditional UPDATE, so an action runs at most once.

    pending -> approved -> executing -> success / blocked / review / error
            -> rejected
    """

    def __init__(self, path: str | Path = ":memory:", ttl: timedelta = timedelta(hours=1)):
        self.ttl = ttl
        self.db = sqlite3.connect(path, timeout=10, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS approvals (
                action_id TEXT PRIMARY KEY, proposal TEXT NOT NULL, digest TEXT NOT NULL,
                policy TEXT NOT NULL, decision TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY, at TEXT NOT NULL, action_id TEXT NOT NULL,
                tool TEXT NOT NULL, digest TEXT NOT NULL, event TEXT NOT NULL
            );
            """
        )

    def add(self, proposal: ActionProposal, reviewed: ControlResult) -> None:
        self.db.execute(
            "INSERT INTO approvals VALUES (?, ?, ?, ?, ?, 'pending', ?)",
            (
                proposal.action_id, proposal.model_dump_json(), proposal.digest(),
                reviewed.policy_result.model_dump_json(), reviewed.decision.model_dump_json(), _now().isoformat(),
            ),
        )

    def pending(self) -> list[dict]:
        rows = self.db.execute(
            "SELECT proposal, digest, created_at FROM approvals WHERE status = 'pending' AND created_at > ? ORDER BY created_at",
            (self._cutoff(),),
        )
        return [
            {**{key: json.loads(row["proposal"])[key] for key in ("action_id", "tool", "arguments")},
             "digest": row["digest"], "created_at": row["created_at"]}
            for row in rows
        ]

    def status(self, action_id: str) -> str | None:
        row = self.db.execute("SELECT status, created_at FROM approvals WHERE action_id = ?", (action_id,)).fetchone()
        if row is None:
            return None
        if row["status"] in {"pending", "approved"} and row["created_at"] <= self._cutoff():
            return "expired"
        return row["status"]

    def review(self, action_id: str, approved: bool) -> bool:
        """Record the reviewer's answer; False when it is no longer pending."""
        status = "approved" if approved else "rejected"
        if not self._move(action_id, "pending", status):
            return False
        proposal, _ = self._load(action_id)
        self.log(proposal, status)
        return True

    def claim(self, action_id: str, from_status: str) -> tuple[ActionProposal, ControlResult] | None:
        """Take exclusive ownership of one action before executing it."""
        return self._load(action_id) if self._move(action_id, from_status, "executing") else None

    def finish(self, action_id: str, status: str) -> None:
        self.db.execute("UPDATE approvals SET status = ? WHERE action_id = ?", (status, action_id))

    def log(self, proposal: ActionProposal, event: str) -> None:
        # Arguments may be sensitive; the audit trail keeps only their digest.
        self.db.execute(
            "INSERT INTO audit (at, action_id, tool, digest, event) VALUES (?, ?, ?, ?, ?)",
            (_now().isoformat(), proposal.action_id, proposal.tool, proposal.digest(), event),
        )

    def audit(self) -> list[dict]:
        return [dict(row) for row in self.db.execute("SELECT at, action_id, tool, digest, event FROM audit ORDER BY id")]

    def _move(self, action_id: str, before: str, after: str) -> bool:
        cursor = self.db.execute(
            "UPDATE approvals SET status = ? WHERE action_id = ? AND status = ? AND created_at > ?",
            (after, action_id, before, self._cutoff()),
        )
        return cursor.rowcount == 1

    def _load(self, action_id: str) -> tuple[ActionProposal, ControlResult]:
        row = self.db.execute("SELECT * FROM approvals WHERE action_id = ?", (action_id,)).fetchone()
        proposal = ActionProposal.model_validate_json(row["proposal"])
        reviewed = ControlResult(
            "review", PolicyResult.model_validate_json(row["policy"]), ControlDecision.model_validate_json(row["decision"])
        )
        return proposal, reviewed

    def _cutoff(self) -> str:
        return (_now() - self.ttl).isoformat()


def _now() -> datetime:
    return datetime.now(timezone.utc)
