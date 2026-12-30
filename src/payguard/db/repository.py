"""Save and read PayGuard data. The only place that writes database queries."""

import hashlib
import uuid
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from payguard.db.models import AuditLog, CheckRequest, Document, KbDocument, User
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
