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
