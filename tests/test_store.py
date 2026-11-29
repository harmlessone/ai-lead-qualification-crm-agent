from dataclasses import replace
from datetime import date

import pytest

from lead_agent.models import LeadStatus, LeadTier


def test_lead_round_trip(store, hot_lead):
    store.add_lead(hot_lead, "fingerprint")
    assert store.get_lead(hot_lead.lead_id) == hot_lead
    assert store.find_by_fingerprint("fingerprint") == hot_lead


def test_missing_lead(store):
    assert store.get_lead("missing") is None
    assert store.find_by_fingerprint("missing") is None


def test_duplicate_rejected(store, hot_lead):
    store.add_lead(hot_lead, "fingerprint")
    with pytest.raises(ValueError, match="exists"):
        store.add_lead(hot_lead, "other")


def test_save_and_candidates(store, hot_lead):
    store.add_lead(hot_lead, "fingerprint")
    updated = replace(
        hot_lead,
        tier=LeadTier.HOT,
        status=LeadStatus.ROUTED,
        follow_up_count=1,
        last_follow_up_at=date(2026, 1, 1),
    )
    store.save_lead(updated)
    assert store.list_follow_up_candidates() == [updated]


def test_save_missing_raises(store, hot_lead):
    with pytest.raises(KeyError):
        store.save_lead(hot_lead)


def test_event_claim_and_release(store):
    assert store.claim_event("event-1")
    assert not store.claim_event("event-1")
    store.release_event("event-1")
    assert store.claim_event("event-1")


def test_invalid_event_id(store):
    with pytest.raises(ValueError, match="event_id"):
        store.claim_event("")


def test_events(store, hot_lead):
    store.add_lead(hot_lead, "fingerprint")
    store.append_event(hot_lead.lead_id, "test", {"ok": True})
    assert store.event_count(hot_lead.lead_id) == 1
