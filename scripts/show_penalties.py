"""List the current penalty percentages for adult employees in the retail award."""

from pathlib import Path

from payguard.config import get_settings
from payguard.fwc.client import FwcClient

SKIP = ("junior", "apprentice")

if __name__ == "__main__":
    key = get_settings().fwc_api_key.get_secret_value()
    client = FwcClient(key, Path("data/cache/fwc"))
    found = set()
    all_groups = set()
    current_groups = set()
    for row in client.penalties("MA000004"):
        group = str(row["clause_description"])
        all_groups.add(group)
        if row["operative_to"] is not None:
            continue
        current_groups.add(group)
        if not any(word in group.lower() for word in SKIP):
            found.add((group, str(row["penalty_description"]), str(row["rate"])))
    for group, when, rate in sorted(found):
        print(f"{group} | {when} | {rate}%")
    print("\nGroups with no current rows:")
    for group in sorted(all_groups - current_groups):
        print(f"- {group}")
