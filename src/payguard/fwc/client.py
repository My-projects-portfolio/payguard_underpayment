"""Download award rates from the FWC API and keep a copy on disk."""

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx

BASE_URL = "https://api.fwc.gov.au/api/v1"
PAGE_SIZE = 100
MAX_TRIES = 4
CACHE_LIFETIME = timedelta(hours=24)

Row = dict[str, Any]


class FwcApiError(Exception):
    """The FWC API could not give us a complete answer."""


class FwcClient:
    """Reads every page of an award's data, using the saved copy when it is recent."""

    def __init__(self, api_key: str, cache_dir: Path, http: httpx.Client | None = None) -> None:
        self._headers = {"Ocp-Apim-Subscription-Key": api_key}
        self._cache_dir = cache_dir
        self._http = http or httpx.Client(timeout=30)

    def pay_rates(self, award_code: str) -> list[Row]:
        """Base pay for each job level."""
        return self._load(award_code, "pay-rates")

    def classifications(self, award_code: str) -> list[Row]:
        """Job levels, with the award clause that defines each one."""
        return self._load(award_code, "classifications")

    def penalties(self, award_code: str) -> list[Row]:
        """Penalty percentages, such as 250 for some public holidays."""
        return self._load(award_code, "penalties")

    def _load(self, award_code: str, resource: str) -> list[Row]:
        """Use a recent copy, else download, else fall back to an old copy."""
        path = self._cache_dir / f"{award_code}-{resource}.json"
        saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        if saved is not None:
            age = datetime.now(UTC) - datetime.fromisoformat(saved["fetched_at"])
            if age < CACHE_LIFETIME:
                return list(saved["rows"])
        try:
            rows = self._download(f"{BASE_URL}/awards/{award_code}/{resource}")
        except FwcApiError:
            if saved is None:
                raise
            return list(saved["rows"])
        path.parent.mkdir(parents=True, exist_ok=True)
        content = {"fetched_at": datetime.now(UTC).isoformat(), "rows": rows}
        path.write_text(json.dumps(content), encoding="utf-8")
        return rows

    def _download(self, url: str) -> list[Row]:
        """Ask for page 1, 2, 3... until the FWC says there are no more."""
        rows: list[Row] = []
        page = 1
        while True:
            body = self._get(url, page)
            meta = body["_meta"]
            if meta["current_page"] != page:
                raise FwcApiError(f"Asked for page {page}, got page {meta['current_page']}")
            rows.extend(body["results"])
            if not meta["has_more_results"]:
                break
            page += 1
        if len(rows) != meta["result_count"]:
            raise FwcApiError(f"Expected {meta['result_count']} rows, got {len(rows)}")
        return rows

    def _get(self, url: str, page: int) -> dict[str, Any]:
        """One request. Waits and tries again if the FWC is busy."""
        problem = ""
        for attempt in range(MAX_TRIES):
            if attempt > 0:
                time.sleep(2**attempt)  # 2, 4, then 8 seconds
            try:
                response = self._http.get(
                    url, params={"limit": PAGE_SIZE, "page": page}, headers=self._headers
                )
            except httpx.TransportError as error:
                problem = type(error).__name__
                continue
            if response.status_code == 200:
                body: dict[str, Any] = response.json()
                return body
            problem = f"status {response.status_code}"
            if response.status_code != 429 and response.status_code < 500:
                break  # e.g. 401 wrong key: trying again would not help
        raise FwcApiError(f"FWC request failed: {problem}")
