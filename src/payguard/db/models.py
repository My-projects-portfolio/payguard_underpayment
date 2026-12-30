"""Layer 1 tables: users, profiles, requests, documents, conversations, messages, audit log."""

import enum
import uuid
from datetime import date, datetime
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
