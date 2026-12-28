# Step 4: Payroll domain models (Pydantic) and the first ADR

> **Goal:** define the shared language of PayGuard (employee, shift, payslip, award rate, evidence, finding) as validated, immutable models, with tests that prove bad data is rejected.
> **Status in PayGuard:** ✅ done 2026-12-22 · Step 4 PR squash-merged · 14 tests passing
> **Time:** about 1.5 hours.

---

## 1. Concepts

### 1.1 Domain model
Code that represents the real-world things of the business and their rules, **independent** of databases, web frameworks or LLMs. Every later part (pay engine, database, agents, API) imports these models, so they all speak the same language.

### 1.2 Pydantic
You declare fields with types and constraints; Pydantic **validates** data when an object is created and raises `ValidationError` if anything is wrong. In Week 2, LLM output arrives as a dict and goes through `Model.model_validate(dict)`, so Pydantic is the first defence against hallucinated or malformed extractions.

### 1.3 Decimal, never float, for money
```python
>>> 0.1 + 0.2
0.30000000000000004
>>> from decimal import Decimal
>>> Decimal("0.1") + Decimal("0.2")
Decimal('0.3')
```
Wages must be exact to the cent, so money, rates and hours are `Decimal`, always created **from strings** (`Decimal("25.65")`, not `Decimal(25.65)`).

### 1.4 Invariants and validators
An invariant is a rule that must always hold ("a shift ends after it starts", "payslip lines add up to the gross"). A `@model_validator(mode="after")` checks it after all fields are parsed. If an invalid object can't be created, the rest of the code never has to defend against it.

### 1.5 Immutability and strictness
`ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)`:
- `frozen=True`: objects can't be changed after creation (evidence is never silently edited).
- `extra="forbid"`: unknown fields are rejected (an LLM inventing `"bonus_rate"` is caught).
- `str_strip_whitespace=True`: `"  E001 "` becomes `"E001"`.
We also use `tuple` instead of `list` for collections, so they're immutable too.

### 1.6 Reusable constrained types with `Annotated`
`Money = Annotated[Decimal, Field(max_digits=12, decimal_places=2)]` defines the rule once; every `Money` field reuses it.

### 1.7 Provenance and grounding in the data model
- `AwardRate.source` records where every rate came from.
- An `Evidence` of type `interpretation` **must** carry a citation.
- A `Finding` **must** reference at least one piece of evidence.
Hallucination control starts in the schema, long before any prompt.

### 1.8 Architecture Decision Records (ADRs)
Short documents (Context → Decision → Consequences) that capture *why* a significant choice was made. Stored in `docs/adr/NNNN-title.md`, numbered, never deleted (superseded instead).

---

## 2. Implementation

### 4.1 Branch, progress files and dependency
```powershell
git switch main
git pull
git switch -c feat/domain-models
New-Item -ItemType Directory -Force docs\steps
```
- Replace `docs\done.md` with the latest version (`code docs\done.md`, paste, save).
- Add the step guides: `code docs\steps\step-01-project-setup-and-git.md` (and step-02, step-03, and this file), paste, save.

```powershell
uv add pydantic
```
Runtime dependency (no `--dev`). Then in `pyproject.toml`, under `[tool.mypy]`, add:
```toml
plugins = ["pydantic.mypy"]
```
The plugin teaches mypy how Pydantic builds `__init__` from fields, so it can type-check model construction.

### 4.2 Package layout
```
src/payguard/domain/
├─ __init__.py    # public interface (what other modules import)
├─ types.py       # Money, HourlyRate, Hours, Confidence, AwardCode
├─ enums.py       # EmploymentType, PayLineCategory, EvidenceType
├─ base.py        # DomainModel: shared config
├─ payroll.py     # Employee, Shift, PayLine, Payslip
├─ award.py       # AwardRate
└─ evidence.py    # Citation, Evidence, Finding
```
```powershell
New-Item -ItemType Directory -Force src\payguard\domain
```
Create each file with `code <path>` and paste in VS Code.

### 4.3 `src/payguard/domain/types.py`
```python
"""Shared value types. Decimal, never float, for anything financial."""

from decimal import Decimal
from typing import Annotated

from pydantic import Field

Money = Annotated[Decimal, Field(max_digits=12, decimal_places=2)]
HourlyRate = Annotated[Decimal, Field(gt=0, max_digits=8, decimal_places=4)]
Hours = Annotated[Decimal, Field(ge=0, max_digits=6, decimal_places=2)]
Confidence = Annotated[float, Field(ge=0.0, le=1.0)]
AwardCode = Annotated[str, Field(pattern=r"^MA\d{6}$")]  # e.g. MA000004
```

### 4.4 `src/payguard/domain/enums.py`
```python
"""Fixed vocabularies used across PayGuard."""

from enum import StrEnum


class EmploymentType(StrEnum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CASUAL = "casual"


class PayLineCategory(StrEnum):
    ORDINARY = "ordinary"
    OVERTIME = "overtime"
    PENALTY = "penalty"
    CASUAL_LOADING = "casual_loading"
    ALLOWANCE = "allowance"
    LEAVE = "leave"
    OTHER = "other"


class EvidenceType(StrEnum):
    """The five evidence types from the deck's blackboard."""

    FACT = "fact"
    ASSUMPTION = "assumption"
    MISSING = "missing"
    INTERPRETATION = "interpretation"
    HYPOTHESIS = "hypothesis"
```
`StrEnum` members behave like strings (`EmploymentType.CASUAL == "casual"`), which makes JSON and database storage simple.

### 4.5 `src/payguard/domain/base.py`
```python
from pydantic import BaseModel, ConfigDict


class DomainModel(BaseModel):
    """Base for all domain models: immutable, strict about unknown fields."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)
```

### 4.6 `src/payguard/domain/payroll.py`
```python
"""Payroll records: what was worked and what was paid."""

from datetime import date, datetime
from decimal import Decimal
from typing import Self

from pydantic import Field, model_validator

from payguard.domain.base import DomainModel
from payguard.domain.enums import EmploymentType, PayLineCategory
from payguard.domain.types import AwardCode, HourlyRate, Hours, Money


class Employee(DomainModel):
    employee_id: str = Field(min_length=1, description="Pseudonymous ID, never a real name")
    award_code: AwardCode
    classification_level: int = Field(ge=1, le=8)
    employment_type: EmploymentType
    start_date: date


class Shift(DomainModel):
    employee_id: str = Field(min_length=1)
    start: datetime
    end: datetime
    unpaid_break_minutes: int = Field(default=0, ge=0, le=240)

    @model_validator(mode="after")
    def _check_times(self) -> Self:
        if self.end <= self.start:
            raise ValueError("shift end must be after start")
        if self.unpaid_break_minutes * 60 >= (self.end - self.start).total_seconds():
            raise ValueError("break cannot be as long as the shift")
        return self

    @property
    def worked_hours(self) -> Decimal:
        seconds = int((self.end - self.start).total_seconds()) - self.unpaid_break_minutes * 60
        return (Decimal(seconds) / Decimal(3600)).quantize(Decimal("0.01"))


class PayLine(DomainModel):
    description: str = Field(min_length=1)
    category: PayLineCategory
    hours: Hours | None = None
    rate: HourlyRate | None = None
    amount: Money  # negative allowed, for deductions

    @model_validator(mode="after")
    def _hours_and_rate_together(self) -> Self:
        if (self.hours is None) != (self.rate is None):
            raise ValueError("hours and rate must both be set or both be empty")
        return self


class Payslip(DomainModel):
    employee_id: str = Field(min_length=1)
    period_start: date
    period_end: date
    pay_date: date
    lines: tuple[PayLine, ...] = Field(min_length=1)
    gross: Money

    @model_validator(mode="after")
    def _check_payslip(self) -> Self:
        if self.period_end < self.period_start:
            raise ValueError("period_end is before period_start")
        total = sum((line.amount for line in self.lines), start=Decimal("0"))
        if total != self.gross:
            raise ValueError(f"lines add up to {total} but gross is {self.gross}")
        return self
```
Design notes: datetimes (not times) let a shift cross midnight; `worked_hours` is a plain `@property` because it's derived, never stored.

### 4.7 `src/payguard/domain/award.py`
```python
"""Award pay rates, as published by the Fair Work Commission."""

from datetime import date

from pydantic import Field

from payguard.domain.base import DomainModel
from payguard.domain.enums import EmploymentType
from payguard.domain.types import AwardCode, HourlyRate


class AwardRate(DomainModel):
    award_code: AwardCode
    classification_level: int = Field(ge=1, le=8)
    employment_type: EmploymentType
    effective_from: date
    hourly_rate: HourlyRate
    source: str = Field(min_length=1, description="Where the rate came from, e.g. FWC MAPD API")
```

### 4.8 `src/payguard/domain/evidence.py`
```python
"""Blackboard evidence, citations and findings."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Self
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from payguard.domain.base import DomainModel
from payguard.domain.enums import EvidenceType, PayLineCategory
from payguard.domain.types import Confidence, Money


class Citation(DomainModel):
    document_title: str = Field(min_length=1)
    clause_ref: str = Field(min_length=1, examples=["cl. 29.2"])
    page: int | None = Field(default=None, ge=1)
    quote: str | None = None


class Evidence(DomainModel):
    """One item on the shared blackboard, written by an agent or tool."""

    id: UUID = Field(default_factory=uuid4)
    request_id: str = Field(min_length=1)
    type: EvidenceType
    statement: str = Field(min_length=1)
    created_by: str = Field(min_length=1, description="Agent or tool name")
    confidence: Confidence = 1.0
    citations: tuple[Citation, ...] = ()
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @model_validator(mode="after")
    def _interpretations_need_citations(self) -> Self:
        if self.type is EvidenceType.INTERPRETATION and not self.citations:
            raise ValueError("an interpretation must cite at least one source")
        return self


class Finding(DomainModel):
    """A gap between what should have been paid and what was paid."""

    request_id: str = Field(min_length=1)
    employee_id: str = Field(min_length=1)
    period_start: date
    period_end: date
    category: PayLineCategory
    expected: Money
    paid: Money
    confidence: Confidence
    evidence_ids: tuple[UUID, ...] = Field(min_length=1)

    @property
    def gap(self) -> Decimal:
        return self.expected - self.paid

    @property
    def is_underpayment(self) -> bool:
        return self.gap > 0
```
`default_factory` runs a function for each new object (a fresh UUID, the current UTC time). A plain default would be shared by every object.

### 4.9 `src/payguard/domain/__init__.py`
```python
"""PayGuard domain models: the shared language of every component."""

from payguard.domain.award import AwardRate
from payguard.domain.enums import EmploymentType, EvidenceType, PayLineCategory
from payguard.domain.evidence import Citation, Evidence, Finding
from payguard.domain.payroll import Employee, PayLine, Payslip, Shift

__all__ = [
    "AwardRate",
    "Citation",
    "Employee",
    "EmploymentType",
    "Evidence",
    "EvidenceType",
    "Finding",
    "PayLine",
    "PayLineCategory",
    "Payslip",
    "Shift",
]
```
Other modules write `from payguard.domain import Payslip` and don't care which file it lives in, so we can reorganise internals freely.

### 4.10 Tests: `tests/test_domain_models.py`
```python
from datetime import date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from payguard.domain import (
    Citation,
    Employee,
    Evidence,
    EvidenceType,
    Finding,
    PayLine,
    PayLineCategory,
    Payslip,
    Shift,
)


def test_worked_hours_subtracts_unpaid_break() -> None:
    shift = Shift(
        employee_id="E001",
        start=datetime(2026, 12, 1, 9, 0),
        end=datetime(2026, 12, 1, 17, 30),
        unpaid_break_minutes=30,
    )
    assert shift.worked_hours == Decimal("8.00")


def test_overnight_shift_is_supported() -> None:
    shift = Shift(
        employee_id="E001",
        start=datetime(2026, 12, 1, 22, 0),
        end=datetime(2026, 12, 2, 6, 0),
    )
    assert shift.worked_hours == Decimal("8.00")


def test_shift_ending_before_start_is_rejected() -> None:
    with pytest.raises(ValidationError, match="end must be after start"):
        Shift(
            employee_id="E001",
            start=datetime(2026, 12, 1, 17, 0),
            end=datetime(2026, 12, 1, 9, 0),
        )


def test_money_rejects_fractions_of_a_cent() -> None:
    with pytest.raises(ValidationError):
        PayLine(description="Ordinary", category=PayLineCategory.ORDINARY, amount=Decimal("10.005"))


def test_hours_and_rate_must_come_together() -> None:
    with pytest.raises(ValidationError, match="both be set"):
        PayLine(
            description="Ordinary",
            category=PayLineCategory.ORDINARY,
            hours=Decimal("8"),
            amount=Decimal("200.00"),
        )


def test_payslip_lines_must_add_up_to_gross() -> None:
    line = PayLine(
        description="Ordinary hours",
        category=PayLineCategory.ORDINARY,
        hours=Decimal("8"),
        rate=Decimal("25.00"),
        amount=Decimal("200.00"),
    )
    with pytest.raises(ValidationError, match="lines add up to"):
        Payslip(
            employee_id="E001",
            period_start=date(2026, 12, 1),
            period_end=date(2026, 12, 7),
            pay_date=date(2026, 12, 9),
            lines=(line,),
            gross=Decimal("250.00"),
        )


def test_unknown_fields_are_rejected() -> None:
    # This is how LLM output will arrive in Week 2: as a dict.
    with pytest.raises(ValidationError, match="Extra inputs"):
        Employee.model_validate(
            {
                "employee_id": "E001",
                "award_code": "MA000004",
                "classification_level": 1,
                "employment_type": "casual",
                "start_date": "2026-01-01",
                "favourite_colour": "blue",
            }
        )


def test_invalid_award_code_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Employee.model_validate(
            {
                "employee_id": "E001",
                "award_code": "RETAIL",
                "classification_level": 1,
                "employment_type": "casual",
                "start_date": "2026-01-01",
            }
        )


def test_interpretation_requires_a_citation() -> None:
    with pytest.raises(ValidationError, match="must cite"):
        Evidence(
            request_id="R1",
            type=EvidenceType.INTERPRETATION,
            statement="Sunday work attracts a penalty rate",
            created_by="employment_rules",
        )
    ok = Evidence(
        request_id="R1",
        type=EvidenceType.INTERPRETATION,
        statement="Sunday work attracts a penalty rate",
        created_by="employment_rules",
        citations=(Citation(document_title="General Retail Industry Award", clause_ref="cl. 29"),),
    )
    assert ok.confidence == 1.0


def test_finding_gap_and_underpayment() -> None:
    finding = Finding(
        request_id="R1",
        employee_id="E001",
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 7),
        category=PayLineCategory.PENALTY,
        expected=Decimal("312.50"),
        paid=Decimal("250.00"),
        confidence=0.9,
        evidence_ids=(uuid4(),),
    )
    assert finding.gap == Decimal("62.50")
    assert finding.is_underpayment


def make_payslip(period_end: date) -> Payslip:
    line = PayLine(
        description="Ordinary hours",
        category=PayLineCategory.ORDINARY,
        hours=Decimal("8"),
        rate=Decimal("25.00"),
        amount=Decimal("200.00"),
    )
    return Payslip(
        employee_id="E001",
        period_start=date(2026, 12, 1),
        period_end=period_end,
        pay_date=date(2026, 12, 9),
        lines=(line,),
        gross=Decimal("200.00"),
    )


def test_valid_payslip_is_accepted() -> None:
    assert make_payslip(date(2026, 12, 7)).gross == Decimal("200.00")


def test_payslip_period_must_be_in_order() -> None:
    with pytest.raises(ValidationError, match="period_end is before"):
        make_payslip(date(2026, 11, 30))


def test_break_as_long_as_shift_is_rejected() -> None:
    with pytest.raises(ValidationError, match="break cannot be"):
        Shift(
            employee_id="E001",
            start=datetime(2026, 12, 1, 9, 0),
            end=datetime(2026, 12, 1, 10, 0),
            unpaid_break_minutes=60,
        )
```
The last three tests were added after reading the coverage report: it showed `payroll.py` lines never run by any test (the break rule, the period-order rule, and the `return self` of a **valid** payslip). Lesson: a high coverage % is not enough; look at *which* lines are missed, and always test that good data is accepted as well as that bad data is refused.

Testing mindset: most tests check that **bad data is rejected**. `pytest.raises(..., match="...")` also checks the error message, so the test fails if the wrong rule fires.

### 4.11 Run the checks
```powershell
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest
```
Expected: **14 passed** (13 domain tests + smoke test), and `payguard/domain` at 100% coverage.

How to read the coverage table: the `Missing` column lists line numbers no test executed. Open those lines and ask "which rule is that, and why isn't it tested?"

### 4.12 First ADR: `docs/adr/0001-decimal-and-pydantic-for-domain.md`
```powershell
New-Item -ItemType Directory -Force docs\adr
code docs\adr\0001-decimal-and-pydantic-for-domain.md
```
```markdown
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
```

### 4.13 Commit, PR, merge
```powershell
git add .
git status
git commit -m "feat(domain): add payroll, award and evidence models with tests"
git push -u origin feat/domain-models
```
Open the PR → green checks → **Squash and merge** →
```powershell
git switch main
git pull
git branch -D feat/domain-models
uv run pytest
```

---

## 3. Verify
- `uv run pytest` on `main`: **14 passed**.
- `uv run python` → `from payguard.domain import Shift` → create a shift whose end is before its start → read the clear `ValidationError`.
- The PR shows both checks green.

---

## 4. Pitfalls and troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| mypy: `Unexpected keyword argument` when creating models | Pydantic mypy plugin not enabled | Add `plugins = ["pydantic.mypy"]` under `[tool.mypy]` |
| `ModuleNotFoundError: payguard.domain` | Missing `__init__.py`, or the folder isn't under `src/payguard/` | Check the path; run `uv sync` |
| Test expecting a `ValidationError` passes for the wrong reason | No `match=` | Always add `match="part of the message"` |
| Money comparison off by tiny amounts | `Decimal(25.65)` created from a float | Always `Decimal("25.65")` |
| `decimal_places` error on a valid-looking value | Too many decimals, e.g. `"10.005"` for Money | That's the rule working; round with `.quantize(Decimal("0.01"))` where rounding is intended |
| Ruff `W292 No newline at end of file` on every new file (hit 2026-12-16) | VS Code doesn't add a final newline by default | `uv run ruff check . --fix` (or `ruff format .`); permanently: VS Code setting **Files: Insert Final Newline** = on |
| Coverage 98% but lines 33, 67, 71 of `payroll.py` missed (hit 2026-12-22) | Only failure paths tested; one rule untested | Added 3 tests (valid payslip, period order, long break) |
| Hooks modify files and block the commit | Formatter or end-of-file fixer changed something | `git add .`, commit again |

---

## 5. Reuse in another project
- Put business types in a `domain/` package with **no** imports from database, web or LLM code.
- One `DomainModel` base with `frozen=True, extra="forbid"`.
- Constrained types via `Annotated` for money, IDs and scores.
- Validators for every rule a domain expert would state as "always".
- Test rejection paths, not only happy paths; write an ADR for each non-obvious choice.

## 6. Cheat sheet
```python
Model(**fields)  # build from Python values
Model.model_validate(dict)  # build from a dict (e.g. LLM JSON)
Model.model_validate_json(str)  # build from a JSON string
obj.model_dump()  # to dict;  obj.model_dump_json() to JSON
obj.model_copy(update={...})  # changed copy of a frozen object
Model.model_json_schema()  # JSON Schema (used for LLM structured output in Week 2)
```
