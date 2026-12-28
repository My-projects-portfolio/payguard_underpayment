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
