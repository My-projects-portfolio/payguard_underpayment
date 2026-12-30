# Step 6: Knowledge base registration and FWC rates client

> **Goal:** give PayGuard its two official sources: the award (rules in words) and the FWC API (rates in numbers).
> **Status in PayGuard:** built 2026-12-29 to 2026-12-30 · PR #4 · 33 tests passing

---

## 1. Concepts

### 1.1 Two sources, two jobs
| Source | Gives | Used for | Where it is kept |
|---|---|---|---|
| Award PDF | Rules in sentences | Explaining, with clause and page | File in `data/kb`, details in `kb_documents` |
| FWC API | Rates and percentages | Calculating | `data/cache/fwc` (JSON) |

The PDF itself is not in the database. The database stores its path and fingerprint. `kb_chunks` stays empty until the award is split into clauses (3 January).

### 1.2 Hash (sha256)
A 64-character fingerprint of a file. The same file always gives the same hash; any change gives a different one. It proves which version was used.

### 1.3 Provenance
Knowing where information came from: source URL, version, date and hash.

### 1.4 Idempotent
Running something twice gives the same result as once. The register script says "Already registered" the second time.

### 1.5 Pagination
The API sends data in pages. The client asks for page 1, 2, 3... until `has_more_results` is false, then checks the total.

### 1.6 Cache and retries
A copy younger than 24 hours is reused. On 429 (busy) or a server error, the client waits 2, 4, then 8 seconds. If the FWC is down, it uses the old copy.

---

## 2. Implementation

### 6.1 Branch and packages
```powershell
git switch main
git pull
git switch -c feat/knowledge-base
uv add pyyaml httpx
uv add --dev types-pyyaml
```

### 6.2 Download the award
```powershell
New-Item -ItemType Directory -Force data\kb
Invoke-WebRequest -UseBasicParsing -Uri "https://www.fwc.gov.au/documents/modern_awards/pdf/ma000004.pdf" -OutFile data\kb\MA000004.pdf
(Get-FileHash data\kb\MA000004.pdf -Algorithm SHA256).Hash
```

### 6.3 Tables
Added to the end of `src/payguard/db/models.py` (and `date` added to the datetime import):
```python
class KbDocument(IdMixin, TimestampMixin, Base):
    """One exact version of an official source, such as the retail award PDF."""

    __tablename__ = "kb_documents"

    title: Mapped[str] = mapped_column(String(300))
    award_code: Mapped[str] = mapped_column(String(8), index=True)
    source_url: Mapped[str] = mapped_column(String(500))
    version: Mapped[str] = mapped_column(String(50))
    effective_from: Mapped[date]
    sha256: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    file_path: Mapped[str] = mapped_column(String(500))

    chunks: Mapped[list["KbChunk"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class KbChunk(IdMixin, TimestampMixin, Base):
    """One searchable piece of a source, with the clause and page a citation needs."""

    __tablename__ = "kb_chunks"

    kb_document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kb_documents.id", ondelete="CASCADE"), index=True
    )
    clause_ref: Mapped[str | None] = mapped_column(String(50))  # e.g. "cl. 17.2"
    page: Mapped[int]
    text: Mapped[str] = mapped_column(Text)

    document: Mapped[KbDocument] = relationship(back_populates="chunks")
```
```powershell
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "create knowledge base tables"
uv run alembic upgrade head
```

### 6.4 Register the PDF
`data/kb/manifest.yaml`
```yaml
documents:
  - title: General Retail Industry Award 2020
    award_code: MA000004
    source_url: https://www.fwc.gov.au/documents/modern_awards/pdf/ma000004.pdf
    version: "2026-12-01 (PR813655)"
    effective_from: 2026-12-01
    sha256: 651880fe3d2acc62bf49ec4d6995aa76b744c8456a11f1aa4d5478dcdfca6875
    file: MA000004.pdf
```

Added to `src/payguard/db/repository.py`:
```python
def get_or_create_kb_document(
    session: Session,
    *,
    title: str,
    award_code: str,
    source_url: str,
    version: str,
    effective_from: date,
    sha256: str,
    file_path: str,
) -> tuple[KbDocument, bool]:
    """Save an official document once. Returns it, and True if it was new."""
    existing = session.scalar(select(KbDocument).where(KbDocument.sha256 == sha256))
    if existing is not None:
        return existing, False
    document = KbDocument(
        title=title,
        award_code=award_code,
        source_url=source_url,
        version=version,
        effective_from=effective_from,
        sha256=sha256,
        file_path=file_path,
    )
    session.add(document)
    session.flush()
    log_action(
        session,
        actor="system",
        action="kb_document.registered",
        entity_type="kb_document",
        entity_id=document.id,
        details={"award_code": award_code, "version": version},
    )
    return document, True
```
`src/payguard/kb/register.py`
```python
"""Register official documents: check each file's fingerprint, then save its details."""

import hashlib
from datetime import date
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from payguard.db.repository import get_or_create_kb_document


class ManifestEntry(BaseModel):
    """One document listed in manifest.yaml."""

    model_config = ConfigDict(extra="forbid")  # a misspelled field name is an error

    title: str
    award_code: str = Field(pattern=r"^MA\d{6}$")
    source_url: str = Field(pattern=r"^https://")
    version: str
    effective_from: date
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    file: str


class FileChangedError(Exception):
    """The file on disk is not the one described in the manifest."""


def load_manifest(path: Path) -> list[ManifestEntry]:
    """Read manifest.yaml and check every field."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [ManifestEntry.model_validate(entry) for entry in data["documents"]]


def file_sha256(path: Path) -> str:
    """The file's fingerprint, the same as Get-FileHash but in lower case."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def register_all(session: Session, manifest_path: Path) -> list[tuple[str, bool]]:
    """Register every document. Returns each title, and True if it was new."""
    results = []
    for entry in load_manifest(manifest_path):
        path = manifest_path.parent / entry.file
        if file_sha256(path) != entry.sha256:
            raise FileChangedError(f"{path} does not match the sha256 in {manifest_path.name}")
        document, created = get_or_create_kb_document(
            session,
            title=entry.title,
            award_code=entry.award_code,
            source_url=entry.source_url,
            version=entry.version,
            effective_from=entry.effective_from,
            sha256=entry.sha256,
            file_path=path.as_posix(),
        )
        results.append((document.title, created))
    return results
```

`scripts/register_kb.py`
```python
"""Register the documents listed in data/kb/manifest.yaml. Safe to run more than once."""

from pathlib import Path

from payguard.db.session import session_scope
from payguard.kb.register import register_all

if __name__ == "__main__":
    with session_scope() as session:
        for title, created in register_all(session, Path("data/kb/manifest.yaml")):
            print(f"{'Registered' if created else 'Already registered'}: {title}")
```

### 6.5 FWC API client
`src/payguard/config.py`
```python
"""Application settings, read from environment variables or a .env file."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All settings in one place. Each field can be overridden by PAYGUARD_<NAME>."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="PAYGUARD_", extra="ignore")

    database_url: str = "sqlite:///./payguard.db"
    fwc_api_key: SecretStr = SecretStr("")  # SecretStr prints as ******


@lru_cache
def get_settings() -> Settings:
    """Load settings once and reuse them (reading .env on every call would be wasteful)."""
    return Settings()
```

`src/payguard/fwc/client.py`
```python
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
```

`scripts/fetch_rates.py`
```python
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
```

### 6.6 Tests
`tests/test_knowledge_base.py`
```python
"""Knowledge base table tests. Each test gets its own empty, temporary database."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import Engine, select, text
from sqlalchemy.exc import IntegrityError

from payguard.db.base import Base
from payguard.db.models import KbChunk, KbDocument
from payguard.db.session import build_engine, session_scope


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    """A new database file with all the tables, closed after the test."""
    test_engine = build_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    Base.metadata.create_all(test_engine)
    yield test_engine
    test_engine.dispose()


def make_award() -> KbDocument:
    """A made-up award document with one chunk."""
    return KbDocument(
        title="Test award",
        award_code="MA000004",
        source_url="https://example.com/award.pdf",
        version="test-1",
        effective_from=date(2026, 7, 1),
        sha256="a" * 64,
        file_path="data/kb/test.pdf",
        chunks=[KbChunk(clause_ref="cl. 1.1", page=3, text="Made-up clause.")],
    )


def test_a_chunk_leads_back_to_its_source(engine: Engine) -> None:
    with session_scope(engine) as session:
        session.add(make_award())
    with session_scope(engine) as session:
        chunk = session.scalars(select(KbChunk)).one()
        assert (chunk.clause_ref, chunk.page) == ("cl. 1.1", 3)
        assert chunk.document.version == "test-1"


def test_the_same_file_cannot_be_registered_twice(engine: Engine) -> None:
    with session_scope(engine) as session:
        session.add(make_award())
    with pytest.raises(IntegrityError, match="UNIQUE"), session_scope(engine) as session:
        session.add(make_award())


def test_deleting_a_document_deletes_its_chunks(engine: Engine) -> None:
    with session_scope(engine) as session:
        session.add(make_award())
    with session_scope(engine) as session:
        session.execute(text("DELETE FROM kb_documents"))
    with session_scope(engine) as session:
        assert session.scalars(select(KbChunk)).all() == []
```

`tests/test_kb_register.py`
```python
"""Registration tests, using a made-up file instead of the real award."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import Engine, select

from payguard.db.base import Base
from payguard.db.models import AuditLog, KbDocument
from payguard.db.session import build_engine, session_scope
from payguard.kb.register import FileChangedError, file_sha256, load_manifest, register_all


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    """A new database file with all the tables, closed after the test."""
    test_engine = build_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    Base.metadata.create_all(test_engine)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def manifest(tmp_path: Path) -> Path:
    """A made-up award file and a manifest that describes it."""
    award = tmp_path / "award.pdf"
    award.write_bytes(b"made-up award")
    path = tmp_path / "manifest.yaml"
    path.write_text(
        f"""documents:
  - title: Test award
    award_code: MA000004
    source_url: https://example.com/award.pdf
    version: test-1
    effective_from: 2026-07-01
    sha256: {file_sha256(award)}
    file: award.pdf
""",
        encoding="utf-8",
    )
    return path


def test_registering_twice_saves_one_row(engine: Engine, manifest: Path) -> None:
    with session_scope(engine) as session:
        assert register_all(session, manifest) == [("Test award", True)]
    with session_scope(engine) as session:
        assert register_all(session, manifest) == [("Test award", False)]
        assert session.scalars(select(KbDocument)).one().version == "test-1"
        assert session.scalars(select(AuditLog.action)).all() == ["kb_document.registered"]


def test_a_changed_file_is_refused(engine: Engine, manifest: Path) -> None:
    (manifest.parent / "award.pdf").write_bytes(b"someone changed this")
    with pytest.raises(FileChangedError), session_scope(engine) as session:
        register_all(session, manifest)


def test_a_misspelled_field_is_refused(manifest: Path) -> None:
    text = manifest.read_text(encoding="utf-8").replace("version:", "verison:")
    manifest.write_text(text, encoding="utf-8")
    with pytest.raises(ValidationError):
        load_manifest(manifest)
```

`tests/test_fwc_client.py`
```python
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
```

---

## 3. Verify
```powershell
uv run python scripts\register_kb.py
uv run python scripts\fetch_rates.py
uv run pytest
```
Expect "Registered" (then "Already registered"), 442 rows with 208 hourly rates, and 33 tests passing.

## 4. What the FWC data taught us
- `base_rate` is weekly and `calculated_rate` is hourly (weekly / 38). Always read a rate with its type.
- Some rows have no rate. Skip them; never treat them as $0.
- "Retail Employee Level 1" appears more than once (a junior row has no rate). Match by ID, not only by name.
- Rates go back to 2015. Choose by the date worked.
- Penalty `rate` is a percentage: 250 means 250% of the base rate.

**Still open before Step 8**
- The PDF says clause 17 changed on 1 December 2026, but no hourly rate from the API starts then. Read clause 17.
- Confirm what `AD`, `AA`, `AP` and an empty employee type mean.

## 5. Pitfalls we hit
| Problem | Cause | Fix |
|---|---|---|
| 22 tests instead of 25 | The new test file didn't exist | Check with `Get-ChildItem tests` |
| `FileNotFoundError: data\kb\manifest.yaml` | Saved in `src\payguard\kb` (code) instead of `data\kb` (data) | `Move-Item` |
| `IndentationError: unexpected indent` | Extra spaces before a pasted line | Lines in a class start at the same position |
| Commit blocked, "files were modified" | End-of-file hook corrected a file | `git add .` and commit again |
| Commit blocked, file over 1000 KB | FWC guide PDF in `docs` | `git restore --staged`, add `docs/*.pdf` to `.gitignore` |

## 6. Reuse elsewhere
- Manifest + hash: any project that depends on outside documents or datasets.
- Client with pages, retries and a cache: any web API.
- A fake server in tests: test failures you can't cause on the real one.
