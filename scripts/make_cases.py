"""Save the made-up payroll cases and their answer sheet in data/synthetic."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from payguard.config import get_settings
from payguard.fwc.client import FwcClient, Row
from payguard.synthetic.generator import make_cases

FOLDER = Path("data/synthetic")
PAY_DATE = date(2026, 10, 12)  # the first week we use


def base_rate(rows: list[Row], level: int) -> Decimal:
    """The official hourly rate for one job level. Stops if there isn't exactly one."""
    found = {
        Decimal(str(row["calculated_rate"]))
        for row in rows
        if row["classification"] == f"Retail Employee Level {level}"
        and row["calculated_rate"] is not None
        and row["calculated_rate_type"] == "Hourly"
        and row["operative_from"] <= PAY_DATE.isoformat()
        and (row["operative_to"] is None or row["operative_to"] >= PAY_DATE.isoformat())
    }
    if len(found) != 1:
        raise SystemExit(f"Level {level}: expected one hourly rate, found {sorted(found)}")
    return found.pop()


if __name__ == "__main__":
    key = get_settings().fwc_api_key.get_secret_value()
    rows = FwcClient(key, Path("data/cache/fwc")).pay_rates("MA000004")
    rates = {level: base_rate(rows, level) for level in (1, 2)}
    print("Base rates:", {level: str(rate) for level, rate in rates.items()})

    pairs = make_cases(rates)
    FOLDER.mkdir(parents=True, exist_ok=True)
    cases = [case.model_dump(mode="json") for case, _ in pairs]
    answers = [answer.model_dump(mode="json") for _, answer in pairs]
    (FOLDER / "cases.json").write_text(json.dumps(cases, indent=2) + "\n", encoding="utf-8")
    (FOLDER / "answers.json").write_text(json.dumps(answers, indent=2) + "\n", encoding="utf-8")

    for case, answer in pairs:
        worker = case.employee
        print(
            f"{case.case_id} | level {worker.classification_level} {worker.employment_type}"
            f" | {answer.mistake} | paid ${answer.was_paid} | owed ${answer.owed}"
        )
