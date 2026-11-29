from __future__ import annotations

from decimal import Decimal

from .models import Lead, LeadTier, QualificationOutcome


class EvidenceBasedScorer:
    """Transparent scoring based only on fields supplied with the lead."""

    FREE_EMAIL_DOMAINS = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com"}

    def score(self, lead: Lead) -> QualificationOutcome:
        points = 0
        reasons: list[str] = []
        missing: list[str] = []

        if lead.requested_demo:
            points += 25
            reasons.append("requested a demo")

        if lead.budget is None:
            missing.append("budget")
        elif lead.budget >= Decimal("5000"):
            points += 25
            reasons.append("budget is at least 5000")
        elif lead.budget >= Decimal("1000"):
            points += 15
            reasons.append("budget is at least 1000")
        elif lead.budget > 0:
            points += 5
            reasons.append("budget is specified")

        if lead.timeline_days is None:
            missing.append("timeline")
        elif lead.timeline_days <= 30:
            points += 20
            reasons.append("timeline is within 30 days")
        elif lead.timeline_days <= 90:
            points += 10
            reasons.append("timeline is within 90 days")
        else:
            points += 5
            reasons.append("timeline is specified")

        if len(lead.pain_points) >= 2:
            points += 20
            reasons.append("multiple documented pain points")
        elif lead.pain_points:
            points += 10
            reasons.append("a documented pain point")
        else:
            missing.append("pain_points")

        if lead.company:
            points += 5
            reasons.append("company is identified")
        else:
            missing.append("company")

        if lead.email:
            domain = lead.email.rsplit("@", 1)[1]
            if domain not in self.FREE_EMAIL_DOMAINS:
                points += 5
                reasons.append("business email domain")

        points = min(points, 100)
        tier = LeadTier.HOT if points >= 70 else LeadTier.WARM if points >= 40 else LeadTier.COLD
        return QualificationOutcome(
            score=points,
            tier=tier,
            reasons=tuple(reasons),
            missing_signals=tuple(missing),
            requires_review=len(missing) >= 3,
        )
