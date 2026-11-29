from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime

from .composer import FollowUpComposer
from .crm import ReliableCRMSync
from .models import ConsentStatus, Lead, LeadStatus, LeadTier, ProcessingSummary
from .outbox import ReliableOutbox
from .policy import FollowUpPolicy
from .scoring import EvidenceBasedScorer
from .security import hash_identifier
from .store import LeadStore


class LeadService:
    def __init__(
        self,
        store: LeadStore,
        scorer: EvidenceBasedScorer,
        policy: FollowUpPolicy,
        composer: FollowUpComposer,
        crm: ReliableCRMSync,
        outbox: ReliableOutbox,
        identity_key: str,
    ) -> None:
        self.store = store
        self.scorer = scorer
        self.policy = policy
        self.composer = composer
        self.crm = crm
        self.outbox = outbox
        self.identity_key = identity_key

    def intake(self, lead: Lead, event_id: str) -> tuple[Lead, bool]:
        fingerprint = hash_identifier(lead.contact_key, self.identity_key)
        if not self.store.claim_event(event_id):
            existing = self.store.find_by_fingerprint(fingerprint) or self.store.get_lead(lead.lead_id)
            if existing is None:
                raise ValueError("duplicate event has no associated lead")
            return existing, True

        existing = self.store.find_by_fingerprint(fingerprint)
        if existing:
            self.store.append_event(existing.lead_id, "lead.duplicate_contact", {"event_id": event_id})
            return existing, True

        try:
            self.store.add_lead(lead, fingerprint)
            self.store.append_event(lead.lead_id, "lead.received", {"source": lead.source.value})
            return self._qualify_and_route(lead), False
        except Exception:
            if self.store.get_lead(lead.lead_id) is None:
                self.store.release_event(event_id)
            raise

    def requalify(self, lead_id: str, event_id: str) -> tuple[Lead, bool]:
        lead = self._required(lead_id)
        if not self.store.claim_event(event_id):
            return lead, True
        return self._qualify_and_route(lead), False

    def grant_consent(self, lead_id: str, event_id: str) -> tuple[Lead, bool]:
        lead = self._required(lead_id)
        if not self.store.claim_event(event_id):
            return lead, True
        status = LeadStatus.QUALIFIED if lead.status == LeadStatus.SUPPRESSED else lead.status
        updated = replace(
            lead,
            consent=ConsentStatus.GRANTED,
            status=status,
            updated_at=datetime.now(UTC),
        )
        self.store.save_lead(updated)
        self.store.append_event(lead_id, "consent.granted", {})
        return updated, False

    def opt_out(self, lead_id: str, event_id: str) -> tuple[Lead, bool]:
        lead = self._required(lead_id)
        if not self.store.claim_event(event_id):
            return lead, True
        updated = replace(
            lead,
            consent=ConsentStatus.REVOKED,
            status=LeadStatus.SUPPRESSED,
            updated_at=datetime.now(UTC),
        )
        self.store.save_lead(updated)
        self.store.append_event(lead_id, "consent.revoked", {})
        return updated, False

    def human_review(
        self, lead_id: str, event_id: str, tier: LeadTier, assigned_owner: str
    ) -> tuple[Lead, bool]:
        lead = self._required(lead_id)
        owner = assigned_owner.strip()
        if not owner or len(owner) > 200:
            raise ValueError("assigned_owner is required and must be at most 200 characters")
        if not self.store.claim_event(event_id):
            return lead, True
        updated = replace(
            lead,
            tier=tier,
            status=LeadStatus.QUALIFIED,
            assigned_owner=owner,
            qualification_reasons=lead.qualification_reasons + ("tier confirmed by human review",),
            updated_at=datetime.now(UTC),
        )
        status = LeadStatus.ROUTED if self.crm.sync(updated) else LeadStatus.REVIEW_REQUIRED
        updated = replace(updated, status=status, updated_at=datetime.now(UTC))
        self.store.save_lead(updated)
        self.store.append_event(lead_id, "lead.human_reviewed", {"tier": tier.value, "owner": owner})
        return updated, False

    def run_follow_ups(self, today: date) -> ProcessingSummary:
        sent = escalated = skipped = 0
        for lead in self.store.list_follow_up_candidates():
            decision = self.policy.decide(lead, today)
            if decision.escalate:
                updated = replace(lead, status=LeadStatus.REVIEW_REQUIRED, updated_at=datetime.now(UTC))
                self.store.save_lead(updated)
                self.store.append_event(lead.lead_id, "follow_up.escalated", {"reason": decision.reason})
                escalated += 1
            elif decision.send:
                message = self.composer.compose(lead)
                if self.outbox.deliver(message):
                    updated = replace(
                        lead,
                        follow_up_count=lead.follow_up_count + 1,
                        last_follow_up_at=today,
                        updated_at=datetime.now(UTC),
                    )
                    self.store.save_lead(updated)
                    self.store.append_event(
                        lead.lead_id, "follow_up.sent", {"correlation_id": message.correlation_id}
                    )
                    sent += 1
                else:
                    updated = replace(lead, status=LeadStatus.REVIEW_REQUIRED, updated_at=datetime.now(UTC))
                    self.store.save_lead(updated)
                    self.store.append_event(lead.lead_id, "follow_up.failed", {})
                    escalated += 1
            else:
                skipped += 1
        return ProcessingSummary(sent=sent, escalated=escalated, skipped=skipped)

    def get(self, lead_id: str) -> Lead:
        return self._required(lead_id)

    def _qualify_and_route(self, lead: Lead) -> Lead:
        outcome = self.scorer.score(lead)
        status = LeadStatus.REVIEW_REQUIRED if outcome.requires_review else LeadStatus.QUALIFIED
        updated = replace(
            lead,
            tier=outcome.tier,
            score=outcome.score,
            qualification_reasons=outcome.reasons,
            status=status,
            updated_at=datetime.now(UTC),
        )
        self.store.save_lead(updated)
        self.store.append_event(
            lead.lead_id,
            "lead.qualified",
            {
                "score": outcome.score,
                "tier": outcome.tier.value,
                "missing_signals": list(outcome.missing_signals),
            },
        )
        if not outcome.requires_review and outcome.tier in {LeadTier.WARM, LeadTier.HOT}:
            status = LeadStatus.ROUTED if self.crm.sync(updated) else LeadStatus.REVIEW_REQUIRED
            updated = replace(updated, status=status, updated_at=datetime.now(UTC))
            self.store.save_lead(updated)
            self.store.append_event(
                lead.lead_id,
                "crm.synced" if status == LeadStatus.ROUTED else "crm.failed",
                {},
            )
        return updated

    def _required(self, lead_id: str) -> Lead:
        lead = self.store.get_lead(lead_id)
        if lead is None:
            raise KeyError(lead_id)
        return lead
