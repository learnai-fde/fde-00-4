# fde-00-4 — Relational SQL, Schemas & Safe Querying

Companion repository for **LearnAI.dev — FDE Roadmap · Module 00.4**.

## What This Project Demonstrates

- **Relational schema & constraints:** Defines `users` and `tickets` tables with primary keys, `UNIQUE` constraints, `CHECK` constraints, and foreign key relationships (`ON DELETE SET NULL`).
- **Indexes:** Creates indexes on `tickets(status)` and `tickets(assignee_id)` to support common filter and join lookups.
- **Transactions:** Groups writes atomically and rolls back partial changes if an error occurs before commit.
- **Parameterized queries:** Binds query parameters via `?` placeholders rather than interpolating strings into SQL.

## Project Structure

```text
fde-00-4/
├── .env.example
├── .gitignore
├── pyproject.toml
├── README.md
├── src/
│   └── fde_00_4/
│       ├── __init__.py
│       └── db.py
└── tests/
    └── test_db.py
