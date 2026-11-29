from __future__ import annotations

import json
import sqlite3
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from .models import ConsentStatus, Lead, LeadSource, LeadStatus, LeadTier


class LeadStore:
    def __init__(self, database_path: str) -> None:
        self.database_path = database_path
        Path(database_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS leads (
                    lead_id TEXT PRIMARY KEY,
                    contact_fingerprint TEXT NOT NULL UNIQUE,
                    full_name TEXT NOT NULL,
                    company TEXT NOT NULL,
                    source TEXT NOT NULL,
                    email TEXT,
                    phone TEXT,
                    pain_points TEXT NOT NULL,
                    budget TEXT,
                    timeline_days INTEGER,
                    requested_demo INTEGER NOT NULL,
                    consent TEXT NOT NULL,
                    status TEXT NOT NULL,
                    tier TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    qualification_reasons TEXT NOT NULL,
                    assigned_owner TEXT,
                    follow_up_count INTEGER NOT NULL,
                    last_follow_up_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS processed_events (
                    event_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    lead_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
                );
                CREATE INDEX IF NOT EXISTS idx_events_lead_id ON events(lead_id);
                """
            )

    def claim_event(self, event_id: str) -> bool:
        if not event_id.strip() or len(event_id) > 128:
            raise ValueError("event_id is required and must be at most 128 characters")
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT OR IGNORE INTO processed_events(event_id, created_at) VALUES (?, ?)",
                (event_id, datetime.now(UTC).isoformat()),
            )
            return cursor.rowcount == 1

    def release_event(self, event_id: str) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM processed_events WHERE event_id = ?", (event_id,))

    def add_lead(self, lead: Lead, contact_fingerprint: str) -> None:
        try:
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO leads VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                    )
                    """,
                    self._values(lead, contact_fingerprint),
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError("lead or contact already exists") from exc

    def save_lead(self, lead: Lead) -> None:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE leads SET
                    full_name=?, company=?, source=?, email=?, phone=?, pain_points=?, budget=?,
                    timeline_days=?, requested_demo=?, consent=?, status=?, tier=?, score=?,
                    qualification_reasons=?, assigned_owner=?, follow_up_count=?, last_follow_up_at=?,
                    created_at=?, updated_at=?
                WHERE lead_id=?
                """,
                (
                    lead.full_name,
                    lead.company,
                    lead.source.value,
                    lead.email,
                    lead.phone,
                    json.dumps(lead.pain_points),
                    str(lead.budget) if lead.budget is not None else None,
                    lead.timeline_days,
                    int(lead.requested_demo),
                    lead.consent.value,
                    lead.status.value,
                    lead.tier.value,
                    lead.score,
                    json.dumps(lead.qualification_reasons),
                    lead.assigned_owner,
                    lead.follow_up_count,
                    lead.last_follow_up_at.isoformat() if lead.last_follow_up_at else None,
                    lead.created_at.isoformat(),
                    lead.updated_at.isoformat(),
                    lead.lead_id,
                ),
            )
            if cursor.rowcount != 1:
                raise KeyError(lead.lead_id)

    def get_lead(self, lead_id: str) -> Lead | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM leads WHERE lead_id = ?", (lead_id,)).fetchone()
        return self._from_row(row) if row else None

    def find_by_fingerprint(self, contact_fingerprint: str) -> Lead | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM leads WHERE contact_fingerprint = ?", (contact_fingerprint,)
            ).fetchone()
        return self._from_row(row) if row else None

    def list_follow_up_candidates(self) -> list[Lead]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM leads ORDER BY created_at").fetchall()
        return [self._from_row(row) for row in rows]

    def append_event(self, lead_id: str, event_type: str, payload: dict[str, object]) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO events(lead_id, event_type, payload, created_at) VALUES (?, ?, ?, ?)",
                (lead_id, event_type, json.dumps(payload, sort_keys=True), datetime.now(UTC).isoformat()),
            )

    def event_count(self, lead_id: str) -> int:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS count FROM events WHERE lead_id = ?", (lead_id,)
            ).fetchone()
        return int(row["count"])

    @staticmethod
    def _values(lead: Lead, contact_fingerprint: str) -> tuple[object, ...]:
        return (
            lead.lead_id,
            contact_fingerprint,
            lead.full_name,
            lead.company,
            lead.source.value,
            lead.email,
            lead.phone,
            json.dumps(lead.pain_points),
            str(lead.budget) if lead.budget is not None else None,
            lead.timeline_days,
            int(lead.requested_demo),
            lead.consent.value,
            lead.status.value,
            lead.tier.value,
            lead.score,
            json.dumps(lead.qualification_reasons),
            lead.assigned_owner,
            lead.follow_up_count,
            lead.last_follow_up_at.isoformat() if lead.last_follow_up_at else None,
            lead.created_at.isoformat(),
            lead.updated_at.isoformat(),
        )

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Lead:
        return Lead(
            lead_id=row["lead_id"],
            full_name=row["full_name"],
            company=row["company"],
            source=LeadSource(row["source"]),
            email=row["email"],
            phone=row["phone"],
            pain_points=tuple(json.loads(row["pain_points"])),
            budget=Decimal(row["budget"]) if row["budget"] is not None else None,
            timeline_days=row["timeline_days"],
            requested_demo=bool(row["requested_demo"]),
            consent=ConsentStatus(row["consent"]),
            status=LeadStatus(row["status"]),
            tier=LeadTier(row["tier"]),
            score=row["score"],
            qualification_reasons=tuple(json.loads(row["qualification_reasons"])),
            assigned_owner=row["assigned_owner"],
            follow_up_count=row["follow_up_count"],
            last_follow_up_at=date.fromisoformat(row["last_follow_up_at"])
            if row["last_follow_up_at"]
            else None,
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )
