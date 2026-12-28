# Step 5: Layer 1 database (SQLAlchemy and Alembic)

> **Goal:** give PayGuard a memory: 7 tables that store users, pay checks, documents, chats and a record of every action.
> **Status in PayGuard:** built 2026-12-22 to 2026-12-28 · 22 tests passing

---

## 1. Concepts

### 1.1 Database, table, row
The database is the whole file (`payguard.db`). A table holds one kind of thing, such as `users`. A row is one real item, such as Mia.

### 1.2 ORM (SQLAlchemy)
An ORM lets you describe tables as Python classes and work with rows as objects. One class is one table, and each `Mapped[...]` line is a column.

### 1.3 Domain models and database models
| | Step 4, `domain/` (Pydantic) | Step 5, `db/models.py` (SQLAlchemy) |
|---|---|---|
| Job | Check data while the program uses it | Describe how data is stored |
| Example | A payslip's lines add up to its gross | A document belongs to one request |

### 1.4 Migrations (Alembic)
Changing `models.py` changes only the design. A migration is a script that applies the change to the real database and keeps the data. It is like a Git commit for your tables.
```
models.py  ->  alembic revision --autogenerate  ->  script  ->  alembic upgrade head  ->  payguard.db
```

### 1.5 Foreign keys
A column that holds the ID of a row in another table. `documents.request_id` says which request a document belongs to. `ondelete="CASCADE"` deletes the child rows with the parent.

### 1.6 Transactions
`session_scope()` saves everything in its block, or nothing. `flush()` sends rows to the database so their IDs can be used; `commit()` makes them permanent.

### 1.7 Repository
One file, `repository.py`, holds all the queries. The rest of the app calls its functions, so a table change is fixed in one place.

---

## 2. Implementation

### 5.1 Branch
```powershell
git switch main
git pull
git switch -c feat/layer1-database
```

### 5.2 Packages and settings
```powershell
uv add sqlalchemy alembic pydantic-settings
```
`src/payguard/config.py`
```python
"""Application settings, read from environment variables or a .env file."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All settings in one place. Each field can be overridden by PAYGUARD_<NAME>."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="PAYGUARD_", extra="ignore")

    database_url: str = "sqlite:///./payguard.db"


@lru_cache
def get_settings() -> Settings:
    """Load settings once and reuse them (reading .env on every call would be wasteful)."""
    return Settings()
```
`.env.example` (goes into Git; the real `.env` never does)
```
PAYGUARD_DATABASE_URL=sqlite:///./payguard.db
```
Add `*.db` to `.gitignore`, then check it with `git check-ignore -v payguard.db`.

### 5.3 Shared base: `src/payguard/db/base.py`
Create `src/payguard/db/__init__.py` with a one-line docstring first.
```python
"""Shared base for all database tables."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, MetaData
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Parent of every table. Its metadata is the catalogue Alembic reads."""

    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


def utc_now() -> datetime:
    """Current time in UTC. Store UTC, convert to local time only for display."""
    return datetime.now(UTC)


class IdMixin:
    """A random UUID primary key."""

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)


class TimestampMixin:
    """When the row was created."""

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
```

### 5.4 The tables
Add to the end of `src/payguard/domain/enums.py`:
```python
class UserRole(StrEnum):
    USER = "user"
    REVIEWER = "reviewer"
    ADMIN = "admin"


class RequestType(StrEnum):
    CHECK = "check"
    QUESTION = "question"


class RequestStatus(StrEnum):
    DRAFT = "draft"
    RUNNING = "running"
    NEEDS_REVIEW = "needs_review"
    DONE = "done"
    FAILED = "failed"


class DocumentKind(StrEnum):
    PAYSLIP = "payslip"
    TIMESHEET = "timesheet"
    CONTRACT = "contract"
    OTHER = "other"


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"
```
`src/payguard/db/models.py`
```python
"""Layer 1 tables: users, profiles, requests, documents, conversations, messages, audit log."""

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from payguard.db.base import Base, IdMixin, TimestampMixin
from payguard.domain.enums import (
    DocumentKind,
    MessageRole,
    RequestStatus,
    RequestType,
    UserRole,
)


def _values(enum_cls: type[enum.Enum]) -> list[str]:
    """Store the enum's value ("needs_review"), not its Python name ("NEEDS_REVIEW")."""
    return [str(member.value) for member in enum_cls]


def enum_column(enum_cls: type[enum.Enum]) -> SAEnum:
    """Portable enum: plain text + a CHECK rule, identical on SQLite and Postgres."""
    return SAEnum(
        enum_cls,
        name=enum_cls.__name__.lower(),
        native_enum=False,
        create_constraint=True,  # without this, the database accepts any text
        length=30,
        values_callable=_values,
    )


class User(IdMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(enum_column(UserRole), default=UserRole.USER)
    is_active: Mapped[bool] = mapped_column(default=True)

    profile: Mapped["Profile | None"] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    requests: Mapped[list["CheckRequest"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    conversations: Mapped[list["Conversation"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Profile(TimestampMixin, Base):
    __tablename__ = "profiles"

    # Primary key = foreign key: this is what makes it exactly one profile per user.
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    display_name: Mapped[str | None] = mapped_column(String(100))
    default_award_code: Mapped[str | None] = mapped_column(String(8))
    consent_given_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(back_populates="profile")


class CheckRequest(IdMixin, TimestampMixin, Base):
    """One underpayment check or question (table: requests)."""

    __tablename__ = "requests"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    type: Mapped[RequestType] = mapped_column(enum_column(RequestType))
    status: Mapped[RequestStatus] = mapped_column(
        enum_column(RequestStatus), default=RequestStatus.DRAFT, index=True
    )
    award_code: Mapped[str | None] = mapped_column(String(8))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(back_populates="requests")
    documents: Mapped[list["Document"]] = relationship(
        back_populates="request", cascade="all, delete-orphan"
    )


class Document(IdMixin, TimestampMixin, Base):
    __tablename__ = "documents"

    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("requests.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[DocumentKind] = mapped_column(enum_column(DocumentKind))
    filename: Mapped[str] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    storage_path: Mapped[str] = mapped_column(String(500))
    size_bytes: Mapped[int]
    is_pseudonymised: Mapped[bool] = mapped_column(default=False)

    request: Mapped[CheckRequest] = relationship(back_populates="documents")


class Conversation(IdMixin, TimestampMixin, Base):
    __tablename__ = "conversations"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    request_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("requests.id", ondelete="SET NULL")
    )
    title: Mapped[str | None] = mapped_column(String(200))

    user: Mapped[User] = relationship(back_populates="conversations")
    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.created_at",
    )


class Message(IdMixin, TimestampMixin, Base):
    __tablename__ = "messages"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[MessageRole] = mapped_column(enum_column(MessageRole))
    content: Mapped[str] = mapped_column(Text)
    citations: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    token_count: Mapped[int | None]

    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class AuditLog(IdMixin, TimestampMixin, Base):
    """Append-only record of actions. No foreign keys: it must outlive what it describes."""

    __tablename__ = "audit_log"

    actor: Mapped[str] = mapped_column(String(100))  # a user id, or an agent/tool name
    action: Mapped[str] = mapped_column(String(100), index=True)  # e.g. "request.created"
    entity_type: Mapped[str] = mapped_column(String(50))  # e.g. "request"
    entity_id: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
```
`create_constraint=True` matters: without it, the database would accept any text as a status.

### 5.5 Opening the database: `src/payguard/db/session.py`
```python
"""Open the database, save changes safely, and always close the connection."""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session

from payguard.config import get_settings


def _enable_foreign_keys(dbapi_connection: Any, _record: Any) -> None:
    """SQLite ignores foreign keys unless each new connection turns them on."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def build_engine(url: str) -> Engine:
    """Create an engine for any database address (tests can pass their own)."""
    engine = create_engine(url)
    if engine.dialect.name == "sqlite":
        event.listen(engine, "connect", _enable_foreign_keys)
    return engine


@lru_cache
def get_engine() -> Engine:
    """The one engine the app shares, using the address from config.py."""
    return build_engine(get_settings().database_url)


@contextmanager
def session_scope(engine: Engine | None = None) -> Iterator[Session]:
    """Save everything if the block succeeds; undo everything if it fails."""
    with Session(engine or get_engine(), expire_on_commit=False) as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
```

### 5.6 Real tables with Alembic
```powershell
uv run alembic init migrations
```
Replace `migrations/env.py` with:
```python
"""Alembic settings: which database to change, and which tables it should have."""

from logging.config import fileConfig

from alembic import context

import payguard.db.models  # noqa: F401  (loads the 7 tables into Base.metadata)
from payguard.config import get_settings
from payguard.db.base import Base
from payguard.db.session import build_engine

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def run_migrations() -> None:
    """Connect to the database from config.py and apply the migrations."""
    engine = build_engine(get_settings().database_url)
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=Base.metadata,
            render_as_batch=True,  # SQLite needs this to change existing tables
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations()
```
```powershell
uv run alembic revision --autogenerate -m "create layer 1 tables"
uv run ruff format .
uv run ruff check . --fix
uv run alembic upgrade head
uv run alembic check
```
Always read a generated script before you run it. Alembic can miss things: a renamed column looks like one deleted and one added.

### 5.7 Saving and reading
`src/payguard/db/repository.py`
```python
"""Save and read PayGuard data. The only place that writes database queries."""

import hashlib
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from payguard.db.models import AuditLog, CheckRequest, Document, User
from payguard.domain.enums import DocumentKind, RequestType


def log_action(
    session: Session,
    *,
    actor: str,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    details: dict[str, Any] | None = None,
) -> None:
    """Record who did what. Never put private data in details."""
    session.add(
        AuditLog(
            actor=actor,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            details=details or {},
        )
    )


def get_user_by_email(session: Session, email: str) -> User | None:
    """Find one user, or return None."""
    return session.scalar(select(User).where(User.email == email.strip().lower()))


def create_user(session: Session, *, email: str, password_hash: str) -> User:
    """Add a user. Emails are stored in lower case, so Mia@ and mia@ are one account."""
    user = User(email=email.strip().lower(), password_hash=password_hash)
    session.add(user)
    session.flush()  # sends the row to the database now, so user.id exists
    log_action(
        session, actor=str(user.id), action="user.created", entity_type="user", entity_id=user.id
    )
    return user


def create_request(
    session: Session, *, user: User, request_type: RequestType, award_code: str | None = None
) -> CheckRequest:
    """Start a pay check or a question for one user."""
    request = CheckRequest(user_id=user.id, type=request_type, award_code=award_code)
    session.add(request)
    session.flush()
    log_action(
        session,
        actor=str(user.id),
        action="request.created",
        entity_type="request",
        entity_id=request.id,
        details={"type": request_type.value},
    )
    return request


def add_document(
    session: Session,
    *,
    request: CheckRequest,
    kind: DocumentKind,
    filename: str,
    content: bytes,
    storage_path: str,
) -> Document:
    """Record an uploaded file. The file itself is stored elsewhere, at storage_path."""
    document = Document(
        request_id=request.id,
        kind=kind,
        filename=filename,
        sha256=hashlib.sha256(content).hexdigest(),
        storage_path=storage_path,
        size_bytes=len(content),
    )
    session.add(document)
    session.flush()
    log_action(
        session,
        actor=str(request.user_id),
        action="document.added",
        entity_type="document",
        entity_id=document.id,
        details={"kind": kind.value},
    )
    return document


def list_requests(session: Session, user_id: uuid.UUID) -> list[CheckRequest]:
    """One user's requests, newest first."""
    query = (
        select(CheckRequest)
        .where(CheckRequest.user_id == user_id)
        .order_by(CheckRequest.created_at.desc())
    )
    return list(session.scalars(query))
```
`scripts/demo_mia.py`
```python
"""Save Mia, one pay check and 4 made-up payslips, then read them back."""

from payguard.db.repository import (
    add_document,
    create_request,
    create_user,
    get_user_by_email,
    list_requests,
)
from payguard.db.session import session_scope
from payguard.domain.enums import DocumentKind, RequestType

EMAIL = "mia@example.com"

# 1. Save: everything in this block is saved together, or not at all.
with session_scope() as session:
    if get_user_by_email(session, EMAIL) is None:
        mia = create_user(session, email=EMAIL, password_hash="not-a-real-hash")  # noqa: S106
        check = create_request(
            session, user=mia, request_type=RequestType.CHECK, award_code="MA000004"
        )
        for week in range(1, 5):
            add_document(
                session,
                request=check,
                kind=DocumentKind.PAYSLIP,
                filename=f"payslip-week-{week}.pdf",
                content=f"made-up payslip {week}".encode(),
                storage_path=f"uploads/payslip-week-{week}.pdf",
            )
        print("Saved Mia")
    else:
        print("Mia is already saved")

# 2. Read: a new session, so this really comes from payguard.db.
with session_scope() as session:
    user = get_user_by_email(session, EMAIL)
    if user is not None:
        for request in list_requests(session, user.id):
            print("5.7 OK", user.email, request.type.value, request.status.value)
            print("documents:", sorted(d.filename for d in request.documents))
```
The demo saves records about 4 payslips. It doesn't create any PDF files.

### 5.8 Tests: `tests/test_database.py`
```python
"""Layer 1 database tests. Each test gets its own empty, temporary database."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, func, select, text
from sqlalchemy.exc import IntegrityError

from payguard.config import get_settings
from payguard.db.base import Base
from payguard.db.models import AuditLog, CheckRequest, Document, User
from payguard.db.repository import (
    add_document,
    create_request,
    create_user,
    get_user_by_email,
    list_requests,
)
from payguard.db.session import build_engine, session_scope
from payguard.domain.enums import DocumentKind, RequestStatus, RequestType

FAKE_HASH = "not-a-real-hash"


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    """A new database file with all the tables, closed after the test."""
    test_engine = build_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    Base.metadata.create_all(test_engine)
    yield test_engine
    test_engine.dispose()


def save_mia(engine: Engine) -> None:
    """Save Mia with one pay check and one payslip."""
    with session_scope(engine) as session:
        mia = create_user(session, email="Mia@Example.com", password_hash=FAKE_HASH)
        check = create_request(session, user=mia, request_type=RequestType.CHECK)
        add_document(
            session,
            request=check,
            kind=DocumentKind.PAYSLIP,
            filename="week-1.pdf",
            content=b"made-up payslip",
            storage_path="uploads/week-1.pdf",
        )


def count(engine: Engine, table: type[Base]) -> int:
    """How many rows a table has."""
    with session_scope(engine) as session:
        return session.scalar(select(func.count()).select_from(table)) or 0


def test_saved_data_can_be_read_back(engine: Engine) -> None:
    save_mia(engine)
    with session_scope(engine) as session:
        mia = get_user_by_email(session, "mia@example.com")
        assert mia is not None
        [check] = list_requests(session, mia.id)
        assert check.status is RequestStatus.DRAFT
        assert [d.filename for d in check.documents] == ["week-1.pdf"]
        assert len(check.documents[0].sha256) == 64


def test_every_action_is_in_the_audit_log(engine: Engine) -> None:
    save_mia(engine)
    with session_scope(engine) as session:
        actions = set(session.scalars(select(AuditLog.action)))
    assert actions == {"user.created", "request.created", "document.added"}


def test_unknown_email_returns_none(engine: Engine) -> None:
    with session_scope(engine) as session:
        assert get_user_by_email(session, "nobody@example.com") is None


def test_two_users_cannot_share_an_email(engine: Engine) -> None:
    save_mia(engine)
    with pytest.raises(IntegrityError), session_scope(engine) as session:
        create_user(session, email="MIA@example.com", password_hash=FAKE_HASH)


def test_database_refuses_an_invalid_status(engine: Engine) -> None:
    save_mia(engine)
    # Plain SQL skips the Python checks, so this tests the database's own rule.
    with pytest.raises(IntegrityError, match="CHECK"), session_scope(engine) as session:
        session.execute(text("UPDATE requests SET status = 'banana'"))


def test_an_error_undoes_everything(engine: Engine) -> None:
    with pytest.raises(RuntimeError), session_scope(engine) as session:
        create_user(session, email="mia@example.com", password_hash=FAKE_HASH)
        raise RuntimeError("something failed halfway")
    assert count(engine, User) == 0
    assert count(engine, AuditLog) == 0


def test_deleting_a_user_keeps_only_the_audit_log(engine: Engine) -> None:
    save_mia(engine)
    with session_scope(engine) as session:
        session.execute(text("DELETE FROM users"))
    assert count(engine, CheckRequest) == 0
    assert count(engine, Document) == 0
    assert count(engine, AuditLog) == 3


def test_migrations_match_the_models(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Fails if someone changes models.py but forgets to write a migration."""
    url = f"sqlite:///{(tmp_path / 'migrated.db').as_posix()}"
    monkeypatch.setenv("PAYGUARD_DATABASE_URL", url)
    get_settings.cache_clear()
    try:
        config = Config("alembic.ini")
        command.upgrade(config, "head")
        command.check(config)
    finally:
        get_settings.cache_clear()
```
Each test uses its own temporary database, so `payguard.db` is never touched.

### 5.9 Documents
- `docs/adr/0002-sqlite-first-then-postgres.md`: why SQLite first
- `docs/data-model.md`: the 7 tables and their rules
- `docs/done.md`: progress log

### 5.10 Commit and pull request
```powershell
git add .
git status
git commit -m "feat(db): add layer 1 database with migrations and tests"
git push -u origin feat/layer1-database
```
The first commit may stop with `Fixing migrations/README`. The hook has added a missing last line. Run `git add .` and the same commit again.

---

## 3. Verify
```powershell
uv run ruff check .
uv run mypy
uv run alembic check
uv run pytest
```
Expected: clean Ruff, 17 source files in mypy, `No new upgrade operations detected.`, and **22 passed**.

To look inside `payguard.db`, use the **SQLite Viewer** extension in VS Code. Look, but don't edit: changes made there skip the Python checks and the audit log.

---

## 4. Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `*.db : The term is not recognized` | File text was pasted into PowerShell | Open the file with `code <path>` and paste it there |
| `No module named 'payguard.db.models'`, or mypy counts too few files | The file was never saved | `Ctrl+S`, then check with `Get-ChildItem` |
| Ruff `W292` | No empty last line | `uv run ruff check . --fix` |
| Ruff fixes 6 errors in the new migration | Alembic writes an older Python style | Nothing to do |
| The database looks empty | The command ran in another folder, so SQLite made a new file there | Always run from the `payguard` folder |
| Deleting a user leaves their requests | SQLite has foreign keys off by default | `session.py` turns them on for every connection |
| `Target database is not up to date` | A migration hasn't been run | `uv run alembic upgrade head` |

---

## 5. Reuse in another project
- Read the database address from settings, never from code.
- Set a naming convention before the first migration.
- Let migrations, and nothing else, change the tables.
- Keep queries in a repository and record actions inside it.
- Test that the database refuses bad data, and that the migrations match the models.

## 6. Cheat sheet
```powershell
uv run alembic revision --autogenerate -m "add phone to users"   # write a migration
uv run alembic upgrade head                                      # run new migrations
uv run alembic check                                             # do design and database match?
uv run alembic current                                           # which migration ran last?
uv run alembic downgrade -1                                      # undo the last one (can lose data)
```
