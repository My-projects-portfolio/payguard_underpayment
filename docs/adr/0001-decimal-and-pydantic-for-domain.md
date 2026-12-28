# 1. Decimal and Pydantic for the domain model

Date: 2026-12-22 · Status: Accepted

## Context
PayGuard calculates wages that must be exact to the cent, and later receives data extracted by LLMs that may be wrong.

## Decision
- All money, rates and hours use `Decimal`, never `float`.
- All domain objects are frozen Pydantic models with `extra="forbid"` and validators for business invariants.

## Consequences
- Bad data fails at creation, close to its source.
- Slightly more verbose code (`Decimal("25.00")` instead of `25.0`).
