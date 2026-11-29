from __future__ import annotations

from decimal import Decimal

import pytest

from lead_agent.composer import FollowUpComposer
from lead_agent.crm import RecordingCRMAdapter, ReliableCRMSync
from lead_agent.models import ConsentStatus, Lead, LeadSource
from lead_agent.outbox import RecordingFollowUpSender, ReliableOutbox
from lead_agent.policy import FollowUpPolicy
from lead_agent.scoring import EvidenceBasedScorer
from lead_agent.service import LeadService
from lead_agent.store import LeadStore


@pytest.fixture
def store(tmp_path):
    return LeadStore(str(tmp_path / "leads.db"))


@pytest.fixture
def crm_adapter():
    return RecordingCRMAdapter()


@pytest.fixture
def sender():
    return RecordingFollowUpSender()


@pytest.fixture
def service(store, crm_adapter, sender):
    return LeadService(
        store=store,
        scorer=EvidenceBasedScorer(),
        policy=FollowUpPolicy(max_follow_ups=2, interval_days=3),
        composer=FollowUpComposer("Demo Services"),
        crm=ReliableCRMSync(crm_adapter, max_attempts=2),
        outbox=ReliableOutbox(sender, max_attempts=2),
        identity_key="identity-key",
    )


@pytest.fixture
def hot_lead():
    return Lead(
        lead_id="LEAD-001",
        full_name="Ada Example",
        company="Example Logistics",
        source=LeadSource.WEBSITE,
        email="ada@example.com",
        pain_points=("Manual lead routing", "Slow follow-up"),
        budget=Decimal("5000"),
        timeline_days=14,
        requested_demo=True,
        consent=ConsentStatus.GRANTED,
    )


@pytest.fixture
def cold_lead():
    return Lead(
        lead_id="LEAD-002",
        full_name="Ben Example",
        company="",
        source=LeadSource.REFERRAL,
        phone="+2348000000000",
    )
