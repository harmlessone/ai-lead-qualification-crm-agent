from __future__ import annotations

from .models import FollowUpMessage, Lead


class FollowUpComposer:
    def __init__(self, company_name: str) -> None:
        self.company_name = company_name.strip() or "Our team"

    def compose(self, lead: Lead) -> FollowUpMessage:
        number = lead.follow_up_count + 1
        return FollowUpMessage(
            lead_id=lead.lead_id,
            subject=f"Following up on your enquiry - {lead.lead_id}",
            body=(
                f"Hello {lead.full_name}, this is a follow-up from {self.company_name} about "
                "the enquiry you submitted. Reply if you would like to continue, update your request, "
                "speak with a person, or stop follow-ups."
            ),
            correlation_id=f"follow-up:{lead.lead_id}:{number}",
        )
