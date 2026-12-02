"""Tests for relational schema, indexes, transactions, and safe parameterized queries."""

import sqlite3

import pytest
from pydantic import ValidationError

from fde_00_4.db import (
    DatabaseConfig,
    apply_schema,
    connect_db,
    create_ticket,
    explain_tickets_by_status,
    get_tickets_by_assignee,
    get_tickets_by_status,
    seed_sample_data,
    transfer_ticket_assignee,
)


def make_memory_db() -> sqlite3.Connection:
    conn = connect_db(DatabaseConfig(database_path=":memory:"))
    apply_schema(conn)
    seed_sample_data(conn)
    return conn


def test_config_rejects_empty_path() -> None:
    with pytest.raises(ValidationError):
        DatabaseConfig(database_path="   ")


def test_schema_creates_expected_indexes() -> None:
    conn = make_memory_db()
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'tickets'"
    ).fetchall()
    index_names = {row["name"] for row in rows}
    assert "idx_tickets_status" in index_names
    assert "idx_tickets_assignee_id" in index_names
    conn.close()


def test_explain_query_plan_uses_status_index() -> None:
    conn = make_memory_db()
    details = explain_tickets_by_status(conn, "open")
    combined = " ".join(details)
    assert "SEARCH" in combined.upper()
    assert "idx_tickets_status" in combined
    conn.close()


def test_foreign_key_enforced_on_invalid_assignee() -> None:
    conn = make_memory_db()
    with pytest.raises(sqlite3.IntegrityError):
        create_ticket(
            conn,
            external_key="FK-CHECK-99999",
            subject="Invalid assignee reference",
            status="open",
            assignee_id=99999,
        )
    conn.close()


def test_check_constraint_rejects_invalid_status() -> None:
    conn = make_memory_db()
    with pytest.raises(sqlite3.IntegrityError):
        create_ticket(
            conn,
            external_key="CHK-INVALID-STATUS",
            subject="Invalid status check",
            status="unknown",
        )
    conn.close()


def test_get_tickets_by_assignee_existing_empty_and_deleted_user() -> None:
    conn = make_memory_db()
    asha_id = conn.execute(
        "SELECT id FROM users WHERE email = ?",
        ("asha@example.com",),
    ).fetchone()["id"]
    ira_id = conn.execute(
        "SELECT id FROM users WHERE email = ?",
        ("ira@example.com",),
    ).fetchone()["id"]

    asha_tickets = get_tickets_by_assignee(conn, asha_id)
    assert [t.external_key for t in asha_tickets] == ["SUP-101", "SUP-102"]

    assert get_tickets_by_assignee(conn, ira_id) == []

    with conn:
        conn.execute("DELETE FROM users WHERE id = ?", (asha_id,))

    assert get_tickets_by_assignee(conn, asha_id) == []

    remaining = conn.execute(
        "SELECT external_key, assignee_id FROM tickets WHERE external_key IN ('SUP-101', 'SUP-102') ORDER BY external_key"
    ).fetchall()
    assert len(remaining) == 2
    assert all(row["assignee_id"] is None for row in remaining)
    conn.close()


def test_on_delete_set_null_preserves_ticket_and_clears_assignee() -> None:
    conn = make_memory_db()
    asha_id = conn.execute(
        "SELECT id FROM users WHERE email = ?",
        ("asha@example.com",),
    ).fetchone()["id"]

    created = create_ticket(
        conn,
        external_key="SET-NULL-105",
        subject="Historical ticket check",
        status="open",
        assignee_id=asha_id,
    )

    with conn:
        conn.execute("DELETE FROM users WHERE id = ?", (asha_id,))

    ticket = conn.execute(
        "SELECT external_key, assignee_id FROM tickets WHERE id = ?",
        (created.id,),
    ).fetchone()
    assert ticket is not None
    assert ticket["external_key"] == "SET-NULL-105"
    assert ticket["assignee_id"] is None
    conn.close()


def test_parameterized_query_filters_by_status_and_blocks_injection() -> None:
    conn = make_memory_db()

    open_tickets = get_tickets_by_status(conn, "open")
    assert len(open_tickets) == 1
    assert open_tickets[0].external_key == "SUP-101"
    assert open_tickets[0].assignee_email == "asha@example.com"

    injected_results = get_tickets_by_status(conn, "open' OR '1'='1")
    assert injected_results == []
    conn.close()


def test_transaction_rolls_back_on_error() -> None:
    conn = make_memory_db()
    original_assignee = conn.execute(
        "SELECT assignee_id FROM tickets WHERE id = ?",
        (1,),
    ).fetchone()["assignee_id"]
    devon_id = conn.execute(
        "SELECT id FROM users WHERE email = ?",
        ("devon@example.com",),
    ).fetchone()["id"]

    with pytest.raises(RuntimeError):
        transfer_ticket_assignee(
            conn,
            ticket_id=1,
            new_assignee_id=devon_id,
            fail_before_commit=True,
        )

    ticket = conn.execute(
        "SELECT assignee_id FROM tickets WHERE id = ?",
        (1,),
    ).fetchone()
    assert ticket["assignee_id"] == original_assignee
    conn.close()


def test_transaction_commits_valid_transfer() -> None:
    conn = make_memory_db()
    devon_id = conn.execute(
        "SELECT id FROM users WHERE email = ?",
        ("devon@example.com",),
    ).fetchone()["id"]

    transfer_ticket_assignee(conn, ticket_id=1, new_assignee_id=devon_id)

    ticket = conn.execute(
        "SELECT assignee_id FROM tickets WHERE id = ?",
        (1,),
    ).fetchone()
    assert ticket["assignee_id"] == devon_id
    conn.close()
