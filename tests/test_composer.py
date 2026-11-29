from dataclasses import replace

from lead_agent.composer import FollowUpComposer


def test_composes_factual_follow_up(hot_lead):
    message = FollowUpComposer("Demo Services").compose(hot_lead)
    assert hot_lead.full_name in message.body
    assert "continue" in message.body
    assert message.correlation_id == "follow-up:LEAD-001:1"


def test_correlation_increments(hot_lead):
    message = FollowUpComposer("").compose(replace(hot_lead, follow_up_count=2))
    assert message.correlation_id.endswith(":3")
    assert "Our team" in message.body
