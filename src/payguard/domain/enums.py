"""Fixed vocabularies used across PayGuard."""

from enum import StrEnum


class EmploymentType(StrEnum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CASUAL = "casual"


class PayLineCategory(StrEnum):
    ORDINARY = "ordinary"
    OVERTIME = "overtime"
    PENALTY = "penalty"
    CASUAL_LOADING = "casual_loading"
    ALLOWANCE = "allowance"
    LEAVE = "leave"
    OTHER = "other"


class EvidenceType(StrEnum):
    """The five evidence types from the deck's blackboard."""

    FACT = "fact"
    ASSUMPTION = "assumption"
    MISSING = "missing"
    INTERPRETATION = "interpretation"
    HYPOTHESIS = "hypothesis"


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
