import pytest

from lead_agent.composer import FollowUpComposer
from lead_agent.crm import CRMAdapter, CRMRecord, RecordingCRMAdapter, ReliableCRMSync
from lead_agent.outbox import FollowUpSender, RecordingFollowUpSender, ReliableOutbox


class FailingCRM(CRMAdapter):
    def __init__(self):
        self.calls = 0

    def sync(self, record: CRMRecord) -> None:
        self.calls += 1
        raise RuntimeError("CRM unavailable")


class FailingSender(FollowUpSender):
    def __init__(self):
        self.calls = 0

    def send(self, message) -> None:
        self.calls += 1
        raise RuntimeError("provider unavailable")


def test_crm_sync(hot_lead):
    adapter = RecordingCRMAdapter()
    assert ReliableCRMSync(adapter).sync(hot_lead)
    assert adapter.records[0].external_id == hot_lead.lead_id


def test_crm_dead_letter(hot_lead):
    adapter = FailingCRM()
    sync = ReliableCRMSync(adapter, max_attempts=2)
    assert not sync.sync(hot_lead)
    assert adapter.calls == 2
    assert len(sync.dead_letters) == 1


def test_follow_up_delivery(hot_lead):
    sender = RecordingFollowUpSender()
    message = FollowUpComposer("Demo").compose(hot_lead)
    assert ReliableOutbox(sender).deliver(message)
    assert sender.sent == [message]


def test_follow_up_dead_letter(hot_lead):
    sender = FailingSender()
    outbox = ReliableOutbox(sender, max_attempts=2)
    message = FollowUpComposer("Demo").compose(hot_lead)
    assert not outbox.deliver(message)
    assert sender.calls == 2
    assert outbox.dead_letters == [message]


@pytest.mark.parametrize(
    "factory",
    [lambda: ReliableCRMSync(RecordingCRMAdapter(), 0), lambda: ReliableOutbox(RecordingFollowUpSender(), 0)],
)
def test_adapter_attempts_must_be_positive(factory):
    with pytest.raises(ValueError, match="positive"):
        factory()
