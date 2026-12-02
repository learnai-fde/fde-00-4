"""Relational schema, transaction helpers, and safe parameterized queries."""

from __future__ import annotations

import os
from pathlib import Path
import sqlite3
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('agent', 'lead', 'viewer'))
);

CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    external_key TEXT NOT NULL UNIQUE,
    subject TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('open', 'in_progress', 'resolved', 'closed')),
    assignee_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status);
CREATE INDEX IF NOT EXISTS idx_tickets_assignee_id ON tickets(assignee_id);
"""


class DatabaseConfig(BaseModel):
    """Validated configuration for the SQLite database."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    database_path: str = Field(default="data/support_ops.db", min_length=1)

    @classmethod
    def from_env(cls, environ: Optional[dict[str, str]] = None) -> DatabaseConfig:
        if environ is None:
            load_dotenv(override=False)
            env = dict(os.environ)
        else:
            env = environ

        return cls(
            database_path=env.get("DATABASE_PATH", "data/support_ops.db"),
        )


class TicketRecord(BaseModel):
    """Typed representation of a ticket row returned from a query."""

    model_config = ConfigDict(extra="forbid")

    id: int
    external_key: str
    subject: str
    status: str
    assignee_id: Optional[int] = None
    assignee_email: Optional[str] = None


def get_connection(db_path: str) -> sqlite3.Connection:
    """Open a SQLite connection with row access and foreign keys enabled."""
    if db_path != ":memory:":
        db_file = Path(db_path)
        db_file.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def connect_db(config: DatabaseConfig) -> sqlite3.Connection:
    """Open a connection using a validated DatabaseConfig instance."""
    return get_connection(config.database_path)


def apply_schema(conn: sqlite3.Connection) -> None:
    """Create tables and indexes idempotently."""
    with conn:
        conn.executescript(SCHEMA_SQL)


def seed_sample_data(conn: sqlite3.Connection) -> None:
    """Insert sample users and tickets using parameterized statements."""
    with conn:
        conn.executemany(
            """
            INSERT OR IGNORE INTO users (email, full_name, role)
            VALUES (?, ?, ?)
            """,
            [
                ("asha@example.com", "Asha Nair", "agent"),
                ("devon@example.com", "Devon Brooks", "lead"),
                ("ira@example.com", "Ira Sen", "viewer"),
            ],
        )

        asha_row = conn.execute(
            "SELECT id FROM users WHERE email = ?",
            ("asha@example.com",),
        ).fetchone()
        devon_row = conn.execute(
            "SELECT id FROM users WHERE email = ?",
            ("devon@example.com",),
        ).fetchone()

        asha_id = asha_row["id"] if asha_row else None
        devon_id = devon_row["id"] if devon_row else None

        conn.executemany(
            """
            INSERT OR IGNORE INTO tickets (external_key, subject, status, assignee_id)
            VALUES (?, ?, ?, ?)
            """,
            [
                ("SUP-101", "Webhook timeout on billing sync", "open", asha_id),
                ("SUP-102", "Stale token error in staging connector", "in_progress", asha_id),
                ("SUP-103", "Missing index on audit events", "resolved", devon_id),
            ],
        )


def create_ticket(
    conn: sqlite3.Connection,
    external_key: str,
    subject: str,
    status: str = "open",
    assignee_id: Optional[int] = None,
) -> TicketRecord:
    """Insert a single ticket safely with bound parameters."""
    cleaned_key = external_key.strip()
    cleaned_subject = subject.strip()
    if not cleaned_key:
        raise ValueError("external_key must not be empty")
    if not cleaned_subject:
        raise ValueError("subject must not be empty")

    with conn:
        cursor = conn.execute(
            """
            INSERT INTO tickets (external_key, subject, status, assignee_id)
            VALUES (?, ?, ?, ?)
            """,
            (cleaned_key, cleaned_subject, status, assignee_id),
        )
        new_id = cursor.lastrowid

    row = conn.execute(
        """
        SELECT
            t.id,
            t.external_key,
            t.subject,
            t.status,
            t.assignee_id,
            u.email AS assignee_email
        FROM tickets AS t
        LEFT JOIN users AS u ON u.id = t.assignee_id
        WHERE t.id = ?
        """,
        (new_id,),
    ).fetchone()

    return TicketRecord(
        id=row["id"],
        external_key=row["external_key"],
        subject=row["subject"],
        status=row["status"],
        assignee_id=row["assignee_id"],
        assignee_email=row["assignee_email"],
    )


def get_tickets_by_status(conn: sqlite3.Connection, status: str) -> list[TicketRecord]:
    """Query tickets by status using a bound parameter."""
    rows = conn.execute(
        """
        SELECT
            t.id,
            t.external_key,
            t.subject,
            t.status,
            t.assignee_id,
            u.email AS assignee_email
        FROM tickets AS t
        LEFT JOIN users AS u ON u.id = t.assignee_id
        WHERE t.status = ?
        ORDER BY t.id ASC
        """,
        (status,),
    ).fetchall()

    return [
        TicketRecord(
            id=row["id"],
            external_key=row["external_key"],
            subject=row["subject"],
            status=row["status"],
            assignee_id=row["assignee_id"],
            assignee_email=row["assignee_email"],
        )
        for row in rows
    ]


def get_tickets_by_assignee(conn: sqlite3.Connection, assignee_id: int) -> list[TicketRecord]:
    """Query tickets for a given assignee ID using a bound parameter."""
    rows = conn.execute(
        """
        SELECT
            t.id,
            t.external_key,
            t.subject,
            t.status,
            t.assignee_id,
            u.email AS assignee_email
        FROM tickets AS t
        LEFT JOIN users AS u ON u.id = t.assignee_id
        WHERE t.assignee_id = ?
        ORDER BY t.id ASC
        """,
        (assignee_id,),
    ).fetchall()

    return [
        TicketRecord(
            id=row["id"],
            external_key=row["external_key"],
            subject=row["subject"],
            status=row["status"],
            assignee_id=row["assignee_id"],
            assignee_email=row["assignee_email"],
        )
        for row in rows
    ]


def explain_tickets_by_status(conn: sqlite3.Connection, status: str) -> list[str]:
    """Return query plan details for filtering tickets by status."""
    rows = conn.execute(
        """
        EXPLAIN QUERY PLAN
        SELECT id, subject
        FROM tickets
        WHERE status = ?
        """,
        (status,),
    ).fetchall()
    return [row["detail"] for row in rows]


def transfer_ticket_assignee(
    conn: sqlite3.Connection,
    ticket_id: int,
    new_assignee_id: int,
    fail_before_commit: bool = False,
) -> None:
    """Update a ticket assignee atomically inside a transaction."""
    with conn:
        cursor = conn.execute(
            """
            UPDATE tickets
            SET assignee_id = ?
            WHERE id = ?
            """,
            (new_assignee_id, ticket_id),
        )
        if cursor.rowcount != 1:
            raise ValueError(f"Ticket id {ticket_id} not found")
        if fail_before_commit:
            raise RuntimeError("Simulated failure before commit")
