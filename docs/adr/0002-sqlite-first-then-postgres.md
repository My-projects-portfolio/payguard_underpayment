# 2. SQLite first, then Postgres

Date: 2026-12-28 · Status: Accepted

## Context
PayGuard needs a database from Week 1. Postgres is the target, because it supports many users at once and can store the vectors we need for searching the award (pgvector). It also needs a server, which adds setup work before there is any data to store.

## Decision
- Week 1 uses SQLite: one local file, no server.
- Week 2 moves to Postgres with pgvector.
- To keep that move small:
  - the database address comes only from settings (`PAYGUARD_DATABASE_URL`)
  - tables are created and changed only through Alembic migrations
  - fixed choices are text plus a CHECK rule, which works the same on both databases
  - all queries live in `repository.py`

## Consequences
- We can build and test Layer 1 straight away, and tests run in seconds.
- SQLite is less strict than Postgres. For example, it ignores foreign keys unless we turn them on, and it doesn't enforce text lengths.
- The migrations haven't been run on Postgres yet, so Week 2 must run the migrations and all the tests there.
- Data in the local SQLite file won't move across. It is made up and can be created again.
