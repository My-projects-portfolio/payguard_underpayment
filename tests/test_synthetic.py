"""Synthetic data tests. The expected dollars were worked out by hand."""

import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest

from payguard.domain import EmploymentType
from payguard.synthetic.generator import Answer, Case, Mistake, make_cases

RATES = {1: Decimal("27.81"), 2: Decimal("28.45")}
FOLDER = Path(__file__).parent.parent / "data" / "synthetic"


def test_same_seed_gives_the_same_cases() -> None:
    assert make_cases(RATES, seed=42) == make_cases(RATES, seed=42)
    assert make_cases(RATES, seed=42) != make_cases(RATES, seed=7)


def test_every_mistake_appears_four_times() -> None:
    counts = Counter(answer.mistake for _, answer in make_cases(RATES))
    assert counts == dict.fromkeys(Mistake, 4)


def test_only_cases_with_a_mistake_are_owed_money() -> None:
    for _, answer in make_cases(RATES):
        assert (answer.owed > 0) == (answer.mistake is not Mistake.NONE)


def test_payslip_hours_match_the_shifts_unless_overtime_is_missing() -> None:
    for case, answer in make_cases(RATES):
        worked = sum((shift.worked_hours for shift in case.shifts), start=Decimal(0))
        on_payslip = sum((line.hours or Decimal(0) for line in case.payslip.lines), Decimal(0))
        assert (worked > on_payslip) == (answer.mistake is Mistake.UNPAID_OVERTIME)


@pytest.mark.parametrize(
    ("case_id", "should_be_paid", "owed"),
    [
        # Casual, level 1, 9 weekday hours: 27.81 x 125% = 34.76, and 34.76 x 9 = 312.84
        ("CASE-003", "312.84", "62.55"),
        # Full-time, level 2, 1 hour of overtime: 28.45 x 150% = 42.68, plus 28.45 x 38
        ("CASE-001", "1123.78", "42.68"),
    ],
)
def test_answers_match_a_hand_calculation(case_id: str, should_be_paid: str, owed: str) -> None:
    answers = {answer.case_id: answer for _, answer in make_cases(RATES)}
    assert answers[case_id].should_be_paid == Decimal(should_be_paid)
    assert answers[case_id].owed == Decimal(owed)


def test_saved_files_match_the_generator() -> None:
    cases = json.loads((FOLDER / "cases.json").read_text(encoding="utf-8"))
    answers = json.loads((FOLDER / "answers.json").read_text(encoding="utf-8"))
    pairs = make_cases(RATES)
    assert [Case.model_validate(row) for row in cases] == [case for case, _ in pairs]
    assert [Answer.model_validate(row) for row in answers] == [answer for _, answer in pairs]


def test_casual_loading_mistake_is_only_given_to_casuals() -> None:
    for case, answer in make_cases(RATES):
        if answer.mistake is Mistake.NO_CASUAL_LOADING:
            assert case.employee.employment_type is EmploymentType.CASUAL
