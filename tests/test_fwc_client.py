"""FWC client tests. A pretend FWC answers, so no key or internet is needed."""

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from payguard.fwc.client import FwcApiError, FwcClient


class FakeFwc:
    """Pretends to be the FWC: three rows, one per page."""

    def __init__(self, *failures: int) -> None:
        self.failures = list(failures)  # status codes to send before working
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.failures:
            return httpx.Response(self.failures.pop(0))
        page = int(request.url.params["page"])
        meta: dict[str, Any] = {
            "current_page": page,
            "has_more_results": page < 3,
            "result_count": 3,
        }
        return httpx.Response(200, json={"_meta": meta, "results": [{"id": page}]})


def make_client(fwc: FakeFwc, folder: Path) -> FwcClient:
    return FwcClient("test-key", folder, httpx.Client(transport=httpx.MockTransport(fwc)))


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    """Skip the real pauses so the tests stay fast."""
    monkeypatch.setattr("payguard.fwc.client.time.sleep", lambda _seconds: None)


def make_copy_old(folder: Path) -> None:
    path = folder / "MA000004-pay-rates.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["fetched_at"] = "2020-01-01T00:00:00+00:00"
    path.write_text(json.dumps(saved), encoding="utf-8")


def test_reads_every_page_and_sends_the_key(tmp_path: Path) -> None:
    fwc = FakeFwc()
    rows = make_client(fwc, tmp_path).pay_rates("MA000004")
    assert [row["id"] for row in rows] == [1, 2, 3]
    assert fwc.requests[0].headers["Ocp-Apim-Subscription-Key"] == "test-key"


def test_second_call_uses_the_saved_copy(tmp_path: Path) -> None:
    fwc = FakeFwc()
    client = make_client(fwc, tmp_path)
    assert client.pay_rates("MA000004") == client.pay_rates("MA000004")
    assert len(fwc.requests) == 3


def test_tries_again_when_the_fwc_is_busy(tmp_path: Path) -> None:
    rows = make_client(FakeFwc(429, 503), tmp_path).pay_rates("MA000004")
    assert len(rows) == 3


def test_a_wrong_key_fails_at_once(tmp_path: Path) -> None:
    fwc = FakeFwc(401)
    with pytest.raises(FwcApiError, match="401"):
        make_client(fwc, tmp_path).pay_rates("MA000004")
    assert len(fwc.requests) == 1


def test_uses_an_old_copy_when_the_fwc_is_down(tmp_path: Path) -> None:
    make_client(FakeFwc(), tmp_path).pay_rates("MA000004")
    make_copy_old(tmp_path)
    rows = make_client(FakeFwc(500, 500, 500, 500), tmp_path).pay_rates("MA000004")
    assert len(rows) == 3
