"""Download the retail award's rates and show a short summary."""

from collections import Counter
from pathlib import Path

from payguard.config import get_settings
from payguard.fwc.client import FwcClient

if __name__ == "__main__":
    key = get_settings().fwc_api_key.get_secret_value()
    client = FwcClient(key, Path("data/cache/fwc"))
    rates = client.pay_rates("MA000004")
    paid = [row for row in rates if row["calculated_rate"] is not None]
    print(f"{len(rates)} rows, {len(paid)} with an hourly rate")
    print("Start dates:", dict(Counter(row["operative_from"] for row in paid)))
    print("Employee types:", dict(Counter(row["employee_rate_type_code"] for row in paid)))
