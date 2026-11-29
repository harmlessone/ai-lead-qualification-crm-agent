from dataclasses import replace
from datetime import date

import pytest

from lead_agent.models import ConsentStatus, LeadStatus, LeadTier
from lead_agent.policy import FollowUpPolicy


def test_eligible(hot_lead):
    assert FollowUpPolicy().decide(replace(hot_lead, tier=LeadTier.HOT), date(2026, 1, 1)).send


def test_consent_required(hot_lead):
    decision = FollowUpPolicy().decide(replace(hot_lead, consent=ConsentStatus.UNKNOWN), date(2026, 1, 1))
    assert decision.reason == "consent_not_granted"


@pytest.mark.parametrize("status", [LeadStatus.SUPPRESSED, LeadStatus.REVIEW_REQUIRED])
def test_paused_statuses(hot_lead, status):
    decision = FollowUpPolicy().decide(replace(hot_lead, status=status), date(2026, 1, 1))
    assert decision.reason == "automation_paused"


def test_cold_lead_blocked(hot_lead):
    decision = FollowUpPolicy().decide(replace(hot_lead, tier=LeadTier.COLD), date(2026, 1, 1))
    assert decision.reason == "cold_lead"


def test_maximum_escalates(hot_lead):
    decision = FollowUpPolicy(max_follow_ups=2).decide(
        replace(hot_lead, tier=LeadTier.HOT, follow_up_count=2), date(2026, 1, 1)
    )
    assert decision.escalate


def test_interval_blocks(hot_lead):
    decision = FollowUpPolicy(interval_days=3).decide(
        replace(hot_lead, tier=LeadTier.HOT, last_follow_up_at=date(2026, 1, 1)),
        date(2026, 1, 2),
    )
    assert decision.reason == "interval_not_elapsed"


def test_invalid_policy():
    with pytest.raises(ValueError, match="positive"):
        FollowUpPolicy(0, 3)
