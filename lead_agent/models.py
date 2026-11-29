from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum


class LeadTier(StrEnum):
    COLD = "cold"
    WARM = "warm"
    HOT = "hot"


class LeadStatus(StrEnum):
    NEW = "new"
    QUALIFIED = "qualified"
    ROUTED = "routed"
    REVIEW_REQUIRED = "review_required"
    SUPPRESSED = "suppressed"


class ConsentStatus(StrEnum):
    UNKNOWN = "unknown"
    GRANTED = "granted"
    REVOKED = "revoked"


class LeadSource(StrEnum):
    WEBSITE = "website"
    WHATSAPP = "whatsapp"
    EMAIL = "email"
    REFERRAL = "referral"
    WEBHOOK = "webhook"


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class Lead:
    lead_id: str
    full_name: str
    company: str
    source: LeadSource
    email: str | None = None
    phone: str | None = None
    pain_points: tuple[str, ...] = ()
    budget: Decimal | None = None
    timeline_days: int | None = None
    requested_demo: bool = False
    consent: ConsentStatus = ConsentStatus.UNKNOWN
    status: LeadStatus = LeadStatus.NEW
    tier: LeadTier = LeadTier.COLD
    score: int = 0
    qualification_reasons: tuple[str, ...] = ()
    assigned_owner: str | None = None
    follow_up_count: int = 0
    last_follow_up_at: date | None = None
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not self.lead_id.strip() or len(self.lead_id) > 128:
            raise ValueError("lead_id is required and must be at most 128 characters")
        if not self.full_name.strip() or len(self.full_name) > 200:
            raise ValueError("full_name is required and must be at most 200 characters")
        if len(self.company) > 200:
            raise ValueError("company must be at most 200 characters")
        if not self.email and not self.phone:
            raise ValueError("an email or phone contact is required")
        if self.email:
            normalized = self.email.strip().lower()
            if len(normalized) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
                raise ValueError("email is invalid")
            object.__setattr__(self, "email", normalized)
        if self.phone:
            normalized_phone = re.sub(r"[\s()\-.]", "", self.phone)
            if not re.fullmatch(r"\+?[0-9]{7,15}", normalized_phone):
                raise ValueError("phone is invalid")
            object.__setattr__(self, "phone", normalized_phone)
        if self.budget is not None and (not self.budget.is_finite() or self.budget < 0):
            raise ValueError("budget must be a finite non-negative amount")
        if self.timeline_days is not None and self.timeline_days <= 0:
            raise ValueError("timeline_days must be positive")
        if not 0 <= self.score <= 100:
            raise ValueError("score must be between 0 and 100")
        if self.follow_up_count < 0:
            raise ValueError("follow_up_count cannot be negative")
        if self.created_at.tzinfo is None or self.updated_at.tzinfo is None:
            raise ValueError("timestamps must be timezone-aware")
        cleaned = tuple(item.strip() for item in self.pain_points if item.strip())
        if any(len(item) > 500 for item in cleaned):
            raise ValueError("pain points must be at most 500 characters each")
        object.__setattr__(self, "pain_points", cleaned)
        object.__setattr__(self, "full_name", self.full_name.strip())
        object.__setattr__(self, "company", self.company.strip())

    @property
    def contact_key(self) -> str:
        return self.email or self.phone or ""


@dataclass(frozen=True, slots=True)
class QualificationOutcome:
    score: int
    tier: LeadTier
    reasons: tuple[str, ...]
    missing_signals: tuple[str, ...]
    requires_review: bool

    def __post_init__(self) -> None:
        if not 0 <= self.score <= 100:
            raise ValueError("qualification score must be between 0 and 100")


@dataclass(frozen=True, slots=True)
class FollowUpMessage:
    lead_id: str
    subject: str
    body: str
    correlation_id: str


@dataclass(frozen=True, slots=True)
class ProcessingSummary:
    sent: int = 0
    escalated: int = 0
    skipped: int = 0

    def __post_init__(self) -> None:
        if min(self.sent, self.escalated, self.skipped) < 0:
            raise ValueError("summary counts cannot be negative")
