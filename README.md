# fde-00-4: Relational SQL, Schemas & Safe Querying

Companion repository for LearnAI.dev: FDE Roadmap, Module 00.4.

## What This Project Demonstrates

- Relational schema and constraints: Defines `users` and `tickets` tables with primary keys, `UNIQUE` constraints, `CHECK` constraints, and a foreign key relationship (`ON DELETE SET NULL`).
- Indexes and query plans: Creates indexes on `tickets(status)` and `tickets(assignee_id)` and inspects query plans via `EXPLAIN QUERY PLAN`.
- Transactions: Groups writes atomically and rolls back changes if an error occurs before commit.
- Parameterized queries: Binds query parameters via `?` placeholders rather than interpolating strings into SQL.

## Project Structure

```text
fde-00-4/
├── .github/
│   └── workflows/
│       └── pytest.yml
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
