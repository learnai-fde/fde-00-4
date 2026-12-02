"""Module 00.4: Relational SQL schemas, indexes, transactions, and safe queries."""

from fde_00_4.db import (
    DatabaseConfig,
    TicketRecord,
    apply_schema,
    connect_db,
    create_ticket,
    explain_tickets_by_status,
    get_connection,
    get_tickets_by_assignee,
    get_tickets_by_status,
    seed_sample_data,
    transfer_ticket_assignee,
)

__all__ = [
    "DatabaseConfig",
    "TicketRecord",
    "apply_schema",
    "connect_db",
    "create_ticket",
    "explain_tickets_by_status",
    "get_connection",
    "get_tickets_by_assignee",
    "get_tickets_by_status",
    "seed_sample_data",
    "transfer_ticket_assignee",
]
