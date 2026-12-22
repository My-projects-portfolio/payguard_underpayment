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
