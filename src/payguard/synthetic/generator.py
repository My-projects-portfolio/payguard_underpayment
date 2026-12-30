"""Make payroll cases with planted mistakes, and the answer sheet for them."""

import random
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from payguard.domain import Employee, EmploymentType, PayLine, PayLineCategory, Payslip, Shift
from payguard.domain.base import DomainModel
from payguard.domain.types import Money

# Percentages printed by scripts/show_penalties.py on 31 Dec 2026 (adults, not shiftworkers).
PERMANENT = {"Ordinary hours": 100, "Saturday": 125, "Sunday": 150, "Overtime": 150}
CASUAL = {"Ordinary hours": 125, "Saturday": 150, "Sunday": 175}

CATEGORY = {
    "Ordinary hours": PayLineCategory.ORDINARY,
    "Saturday": PayLineCategory.PENALTY,
    "Sunday": PayLineCategory.PENALTY,
    "Overtime": PayLineCategory.OVERTIME,
}
# Mondays of weeks after the 1 July 2026 pay rise and before the 1 December award change.
WEEKS = [date(2026, 10, 12), date(2026, 10, 19), date(2026, 11, 9), date(2026, 11, 16)]


class Mistake(StrEnum):
    NONE = "none"
    MISSING_PENALTY = "missing_penalty"
    WRONG_LEVEL = "wrong_level"
    NO_CASUAL_LOADING = "no_casual_loading"
    UNPAID_OVERTIME = "unpaid_overtime"


class Case(DomainModel):
    """What PayGuard is allowed to see."""

    case_id: str
    employee: Employee
    shifts: tuple[Shift, ...]
    payslip: Payslip


class Answer(DomainModel):
    """The correct answer. PayGuard never sees this."""

    case_id: str
    mistake: Mistake
    should_be_paid: Money
    was_paid: Money
    owed: Money


def cents(value: Decimal) -> Decimal:
    """Round to whole cents, with half a cent going up."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def pay_line(kind: str, hours: Decimal, base_rate: Decimal, percent: int) -> PayLine:
    """One payslip line: the rate is rounded to cents first, then multiplied by the hours."""
    rate = cents(base_rate * percent / 100)
    return PayLine(
        description=kind,
        category=CATEGORY[kind],
        hours=hours,
        rate=rate,
        amount=cents(rate * hours),
    )


def make_shift(employee_id: str, day: date, hours: Decimal) -> Shift:
    """A daytime shift with a 30-minute unpaid break, finished before 6 pm."""
    starts_at = time(10, 0) if day.weekday() >= 5 else time(7, 30)  # 5 = Saturday, 6 = Sunday
    start = datetime.combine(day, starts_at)
    end = start + timedelta(minutes=int(hours * 60) + 30)
    return Shift(employee_id=employee_id, start=start, end=end, unpaid_break_minutes=30)


def make_case(
    number: int, mistake: Mistake, base_rates: dict[int, Decimal], rng: random.Random
) -> tuple[Case, Answer]:
    """Make one worker's week, their payslip and the correct answer."""
    monday = rng.choice(WEEKS)
    level = 2 if mistake is Mistake.WRONG_LEVEL else rng.choice([1, 2])

    if mistake is Mistake.UNPAID_OVERTIME:
        employment = EmploymentType.FULL_TIME
    elif mistake is Mistake.NO_CASUAL_LOADING:
        employment = EmploymentType.CASUAL
    elif mistake is Mistake.MISSING_PENALTY:
        employment = EmploymentType.PART_TIME
    else:
        employment = rng.choice([EmploymentType.PART_TIME, EmploymentType.CASUAL])

    employee = Employee(
        employee_id=f"EMP-{number:03d}",
        award_code="MA000004",
        classification_level=level,
        employment_type=employment,
        start_date=date(2025, 2, 3),
    )

    # 1. What was worked: days after Monday, and hours for each day.
    if employment is EmploymentType.FULL_TIME:
        worked = {day: Decimal("7.6") for day in range(5)}  # 5 x 7.6 = 38 hours
        extra = Decimal(rng.choice([1, 2]))
        worked[rng.randrange(5)] += extra
        hours = {"Ordinary hours": Decimal(38), "Overtime": extra}
    else:
        worked = {day: Decimal(rng.choice([4, 5, 6])) for day in sorted(rng.sample(range(5), 2))}
        hours = {"Ordinary hours": sum(worked.values(), start=Decimal(0))}
        if mistake is not Mistake.NO_CASUAL_LOADING:
            weekend_day, kind = rng.choice([(5, "Saturday"), (6, "Sunday")])
            worked[weekend_day] = Decimal(rng.choice([4, 5, 6]))
            hours[kind] = worked[weekend_day]
    shifts = tuple(
        make_shift(employee.employee_id, monday + timedelta(days=day), length)
        for day, length in worked.items()
    )

    # 2. What should be paid.
    percents = CASUAL if employment is EmploymentType.CASUAL else PERMANENT
    correct = [pay_line(k, h, base_rates[level], percents[k]) for k, h in hours.items()]

    # 3. What was paid: the same, except for the planted mistake.
    if mistake in (Mistake.MISSING_PENALTY, Mistake.NO_CASUAL_LOADING):
        paid = [pay_line(k, h, base_rates[level], 100) for k, h in hours.items()]
    elif mistake is Mistake.WRONG_LEVEL:
        paid = [pay_line(k, h, base_rates[level - 1], percents[k]) for k, h in hours.items()]
    elif mistake is Mistake.UNPAID_OVERTIME:
        paid = [line for line in correct if line.description != "Overtime"]
    else:
        paid = correct

    should_be_paid = sum((line.amount for line in correct), start=Decimal(0))
    was_paid = sum((line.amount for line in paid), start=Decimal(0))
    case_id = f"CASE-{number:03d}"
    payslip = Payslip(
        employee_id=employee.employee_id,
        period_start=monday,
        period_end=monday + timedelta(days=6),
        pay_date=monday + timedelta(days=9),
        lines=tuple(paid),
        gross=was_paid,
    )
    answer = Answer(
        case_id=case_id,
        mistake=mistake,
        should_be_paid=should_be_paid,
        was_paid=was_paid,
        owed=should_be_paid - was_paid,
    )
    return Case(case_id=case_id, employee=employee, shifts=shifts, payslip=payslip), answer


def make_cases(
    base_rates: dict[int, Decimal], per_mistake: int = 4, seed: int = 42
) -> list[tuple[Case, Answer]]:
    """Make the full set. The same seed always gives the same cases."""
    rng = random.Random(seed)  # noqa: S311 (test data, not a password)
    mistakes = [mistake for mistake in Mistake for _ in range(per_mistake)]
    rng.shuffle(mistakes)
    return [make_case(n, mistake, base_rates, rng) for n, mistake in enumerate(mistakes, start=1)]
