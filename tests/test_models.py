from datetime import datetime
from decimal import Decimal

import pytest

from lead_agent.models import Lead, LeadSource, LeadTier, ProcessingSummary, QualificationOutcome


def make_lead(**overrides):
    values = {
        "lead_id": "L-1",
        "full_name": "  Ada Example  ",
        "company": " Example Ltd ",
        "source": LeadSource.WEBSITE,
        "email": " ADA@EXAMPLE.COM ",
        "pain_points": (" Need automation ", ""),
    } | overrides
    return Lead(**values)


def test_normalizes_lead_fields():
    lead = make_lead()
    assert lead.full_name == "Ada Example"
    assert lead.company == "Example Ltd"
    assert lead.email == "ada@example.com"
    assert lead.pain_points == ("Need automation",)
    assert lead.contact_key == "ada@example.com"


def test_normalizes_phone():
    lead = make_lead(email=None, phone="+234 (800) 000-0000")
    assert lead.phone == "+2348000000000"
    assert lead.contact_key == lead.phone


@pytest.mark.parametrize(
    "overrides,match",
    [
        ({"lead_id": ""}, "lead_id"),
        ({"full_name": ""}, "full_name"),
        ({"email": None, "phone": None}, "email or phone"),
        ({"email": "bad"}, "email is invalid"),
        ({"email": None, "phone": "12"}, "phone is invalid"),
        ({"budget": Decimal("-1")}, "budget"),
        ({"budget": Decimal("NaN")}, "budget"),
        ({"timeline_days": 0}, "timeline"),
        ({"score": 101}, "score"),
        ({"follow_up_count": -1}, "follow_up_count"),
        ({"created_at": datetime(2026, 1, 1)}, "timezone"),
        ({"pain_points": ("x" * 501,)}, "pain points"),
    ],
)
def test_lead_validation(overrides, match):
    with pytest.raises(ValueError, match=match):
        make_lead(**overrides)


def test_qualification_outcome_validation():
    with pytest.raises(ValueError, match="score"):
        QualificationOutcome(101, LeadTier.HOT, (), (), False)


def test_processing_summary_validation():
    with pytest.raises(ValueError, match="counts"):
        ProcessingSummary(sent=-1)
