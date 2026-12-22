"""Blackboard evidence, citations and findings."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Self
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from payguard.domain.base import DomainModel
from payguard.domain.enums import EvidenceType, PayLineCategory
from payguard.domain.types import Confidence, Money


class Citation(DomainModel):
    document_title: str = Field(min_length=1)
    clause_ref: str = Field(min_length=1, examples=["cl. 29.2"])
    page: int | None = Field(default=None, ge=1)
    quote: str | None = None


class Evidence(DomainModel):
    """One item on the shared blackboard, written by an agent or tool."""

    id: UUID = Field(default_factory=uuid4)
    request_id: str = Field(min_length=1)
    type: EvidenceType
    statement: str = Field(min_length=1)
    created_by: str = Field(min_length=1, description="Agent or tool name")
    confidence: Confidence = 1.0
    citations: tuple[Citation, ...] = ()
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @model_validator(mode="after")
    def _interpretations_need_citations(self) -> Self:
        if self.type is EvidenceType.INTERPRETATION and not self.citations:
            raise ValueError("an interpretation must cite at least one source")
        return self


class Finding(DomainModel):
    """A gap between what should have been paid and what was paid."""

    request_id: str = Field(min_length=1)
    employee_id: str = Field(min_length=1)
    period_start: date
    period_end: date
    category: PayLineCategory
    expected: Money
    paid: Money
    confidence: Confidence
    evidence_ids: tuple[UUID, ...] = Field(min_length=1)

    @property
    def gap(self) -> Decimal:
        return self.expected - self.paid

    @property
    def is_underpayment(self) -> bool:
        return self.gap > 0
