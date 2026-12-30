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
