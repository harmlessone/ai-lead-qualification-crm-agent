from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .models import ConsentStatus, Lead, LeadStatus, LeadTier


@dataclass(frozen=True, slots=True)
class FollowUpDecision:
    send: bool = False
    escalate: bool = False
    reason: str = ""


class FollowUpPolicy:
    def __init__(self, max_follow_ups: int = 3, interval_days: int = 3) -> None:
        if min(max_follow_ups, interval_days) <= 0:
            raise ValueError("follow-up policy values must be positive")
        self.max_follow_ups = max_follow_ups
        self.interval_days = interval_days

    def decide(self, lead: Lead, today: date) -> FollowUpDecision:
        if lead.consent != ConsentStatus.GRANTED:
            return FollowUpDecision(reason="consent_not_granted")
        if lead.status in {LeadStatus.SUPPRESSED, LeadStatus.REVIEW_REQUIRED}:
            return FollowUpDecision(reason="automation_paused")
        if lead.tier == LeadTier.COLD:
            return FollowUpDecision(reason="cold_lead")
        if lead.follow_up_count >= self.max_follow_ups:
            return FollowUpDecision(escalate=True, reason="maximum_reached")
        if lead.last_follow_up_at and (today - lead.last_follow_up_at).days < self.interval_days:
            return FollowUpDecision(reason="interval_not_elapsed")
        return FollowUpDecision(send=True, reason="eligible")
