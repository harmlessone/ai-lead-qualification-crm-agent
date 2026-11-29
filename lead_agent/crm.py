from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .models import Lead


@dataclass(frozen=True, slots=True)
class CRMRecord:
    external_id: str
    full_name: str
    company: str
    tier: str
    score: int
    assigned_owner: str | None
    reasons: tuple[str, ...]


class CRMAdapter(Protocol):
    def sync(self, record: CRMRecord) -> None: ...


class RecordingCRMAdapter:
    def __init__(self) -> None:
        self.records: list[CRMRecord] = []

    def sync(self, record: CRMRecord) -> None:
        self.records.append(record)


class ReliableCRMSync:
    def __init__(self, adapter: CRMAdapter, max_attempts: int = 3) -> None:
        if max_attempts <= 0:
            raise ValueError("max_attempts must be positive")
        self.adapter = adapter
        self.max_attempts = max_attempts
        self.dead_letters: list[CRMRecord] = []

    def sync(self, lead: Lead) -> bool:
        record = CRMRecord(
            external_id=lead.lead_id,
            full_name=lead.full_name,
            company=lead.company,
            tier=lead.tier.value,
            score=lead.score,
            assigned_owner=lead.assigned_owner,
            reasons=lead.qualification_reasons,
        )
        for _ in range(self.max_attempts):
            try:
                self.adapter.sync(record)
                return True
            except RuntimeError:
                continue
        self.dead_letters.append(record)
        return False
