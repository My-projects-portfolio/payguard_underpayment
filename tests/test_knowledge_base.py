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
