from dataclasses import replace
from datetime import date

import pytest

from lead_agent.crm import CRMAdapter, CRMRecord, ReliableCRMSync
from lead_agent.models import ConsentStatus, LeadStatus, LeadTier
from lead_agent.outbox import FollowUpSender, ReliableOutbox


def test_intake_qualifies_and_routes(service, store, crm_adapter, hot_lead):
    lead, duplicate = service.intake(hot_lead, "event-1")
    assert not duplicate
    assert lead.status == LeadStatus.ROUTED
    assert lead.tier == LeadTier.HOT
    assert lead.score == 100
    assert len(crm_adapter.records) == 1
    assert store.event_count(lead.lead_id) == 3


def test_duplicate_event(service, hot_lead):
    first, _ = service.intake(hot_lead, "event-1")
    second, duplicate = service.intake(hot_lead, "event-1")
    assert duplicate and second == first


def test_duplicate_contact(service, store, hot_lead):
    first, _ = service.intake(hot_lead, "event-1")
    changed = replace(hot_lead, lead_id="LEAD-NEW")
    second, duplicate = service.intake(changed, "event-2")
    assert duplicate and second.lead_id == first.lead_id
    assert store.event_count(first.lead_id) == 4


def test_cold_incomplete_requires_review(service, cold_lead):
    lead, _ = service.intake(cold_lead, "event-cold")
    assert lead.status == LeadStatus.REVIEW_REQUIRED
    assert lead.tier == LeadTier.COLD


def test_missing_lead(service):
    with pytest.raises(KeyError):
        service.get("missing")


def test_requalify_is_idempotent(service, hot_lead):
    service.intake(hot_lead, "event-1")
    _, duplicate = service.requalify(hot_lead.lead_id, "event-2")
    assert not duplicate
    _, duplicate = service.requalify(hot_lead.lead_id, "event-2")
    assert duplicate


def test_consent_and_opt_out(service, hot_lead):
    lead = replace(hot_lead, consent=ConsentStatus.UNKNOWN)
    service.intake(lead, "event-1")
    granted, duplicate = service.grant_consent(lead.lead_id, "event-2")
    assert granted.consent == ConsentStatus.GRANTED and not duplicate
    suppressed, _ = service.opt_out(lead.lead_id, "event-3")
    assert suppressed.status == LeadStatus.SUPPRESSED
    assert suppressed.consent == ConsentStatus.REVOKED
    restored, _ = service.grant_consent(lead.lead_id, "event-4")
    assert restored.status == LeadStatus.QUALIFIED


def test_human_review(service, cold_lead, crm_adapter):
    service.intake(cold_lead, "event-1")
    reviewed, duplicate = service.human_review(cold_lead.lead_id, "event-2", LeadTier.WARM, "Sales Team")
    assert not duplicate
    assert reviewed.status == LeadStatus.ROUTED
    assert reviewed.assigned_owner == "Sales Team"
    assert len(crm_adapter.records) == 1


def test_invalid_human_owner(service, cold_lead):
    service.intake(cold_lead, "event-1")
    with pytest.raises(ValueError, match="assigned_owner"):
        service.human_review(cold_lead.lead_id, "event-2", LeadTier.WARM, "")


def test_follow_up_send_and_interval(service, store, sender, hot_lead):
    service.intake(hot_lead, "event-1")
    first = service.run_follow_ups(date(2026, 1, 1))
    assert first.sent == 1
    assert len(sender.sent) == 1
    second = service.run_follow_ups(date(2026, 1, 2))
    assert second.sent == 0 and second.skipped == 1
    assert store.get_lead(hot_lead.lead_id).follow_up_count == 1


def test_max_follow_ups_escalates(service, store, hot_lead):
    service.intake(hot_lead, "event-1")
    stored = store.get_lead(hot_lead.lead_id)
    store.save_lead(replace(stored, follow_up_count=2))
    summary = service.run_follow_ups(date(2026, 1, 1))
    assert summary.escalated == 1
    assert store.get_lead(hot_lead.lead_id).status == LeadStatus.REVIEW_REQUIRED


class FailingSender(FollowUpSender):
    def send(self, message) -> None:
        raise RuntimeError("down")


class FailingCRM(CRMAdapter):
    def sync(self, record: CRMRecord) -> None:
        raise RuntimeError("down")


def test_failed_follow_up_pauses(service, store, hot_lead):
    service.intake(hot_lead, "event-1")
    service.outbox = ReliableOutbox(FailingSender(), max_attempts=1)
    summary = service.run_follow_ups(date(2026, 1, 1))
    assert summary.escalated == 1
    assert store.get_lead(hot_lead.lead_id).status == LeadStatus.REVIEW_REQUIRED


def test_failed_crm_sync_requires_review(service, hot_lead):
    service.crm = ReliableCRMSync(FailingCRM(), max_attempts=1)
    lead, _ = service.intake(hot_lead, "event-1")
    assert lead.status == LeadStatus.REVIEW_REQUIRED


def test_duplicate_event_without_lead(service, store, hot_lead):
    store.claim_event("event-orphan")
    with pytest.raises(ValueError, match="no associated lead"):
        service.intake(hot_lead, "event-orphan")
