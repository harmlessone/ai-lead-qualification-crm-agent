from dataclasses import replace
from decimal import Decimal

from lead_agent.models import LeadTier
from lead_agent.scoring import EvidenceBasedScorer


def test_scores_hot_lead(hot_lead):
    outcome = EvidenceBasedScorer().score(hot_lead)
    assert outcome.tier == LeadTier.HOT
    assert outcome.score == 100
    assert not outcome.requires_review
    assert "requested a demo" in outcome.reasons


def test_scores_cold_incomplete_lead(cold_lead):
    outcome = EvidenceBasedScorer().score(cold_lead)
    assert outcome.tier == LeadTier.COLD
    assert outcome.requires_review
    assert set(outcome.missing_signals) == {"budget", "timeline", "pain_points", "company"}


def test_warm_lead(hot_lead):
    lead = replace(
        hot_lead,
        requested_demo=False,
        budget=Decimal("1000"),
        timeline_days=60,
        pain_points=("One issue",),
        email="person@gmail.com",
    )
    outcome = EvidenceBasedScorer().score(lead)
    assert outcome.tier == LeadTier.WARM
    assert outcome.score == 40


def test_small_budget_and_long_timeline(hot_lead):
    lead = replace(
        hot_lead,
        requested_demo=False,
        budget=Decimal("100"),
        timeline_days=120,
        pain_points=(),
    )
    outcome = EvidenceBasedScorer().score(lead)
    assert outcome.score == 20
    assert outcome.tier == LeadTier.COLD


def test_business_email_adds_signal(hot_lead):
    business = EvidenceBasedScorer().score(replace(hot_lead, requested_demo=False)).score
    free = EvidenceBasedScorer().score(replace(hot_lead, requested_demo=False, email="ada@gmail.com")).score
    assert business == free + 5
