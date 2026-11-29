from __future__ import annotations

import hmac
import secrets
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field, ValidationError

from .composer import FollowUpComposer
from .config import Settings, load_settings
from .crm import RecordingCRMAdapter, ReliableCRMSync
from .models import ConsentStatus, Lead, LeadSource, LeadTier
from .outbox import RecordingFollowUpSender, ReliableOutbox
from .policy import FollowUpPolicy
from .scoring import EvidenceBasedScorer
from .security import RateLimiter, hash_identifier, verify_signature
from .service import LeadService
from .store import LeadStore


class LeadInput(BaseModel):
    event_id: str = Field(min_length=1, max_length=128)
    lead_id: str = Field(min_length=1, max_length=128)
    full_name: str = Field(min_length=1, max_length=200)
    company: str = Field(default="", max_length=200)
    source: LeadSource
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=30)
    pain_points: list[str] = Field(default_factory=list, max_length=10)
    budget: str | None = None
    timeline_days: int | None = Field(default=None, gt=0)
    requested_demo: bool = False
    consent: ConsentStatus = ConsentStatus.UNKNOWN


class EventInput(BaseModel):
    event_id: str = Field(min_length=1, max_length=128)


class ReviewInput(EventInput):
    tier: LeadTier
    assigned_owner: str = Field(min_length=1, max_length=200)


def build_service(settings: Settings) -> LeadService:
    return LeadService(
        store=LeadStore(settings.database_path),
        scorer=EvidenceBasedScorer(),
        policy=FollowUpPolicy(settings.max_follow_ups, settings.follow_up_interval_days),
        composer=FollowUpComposer(settings.company_name),
        crm=ReliableCRMSync(RecordingCRMAdapter()),
        outbox=ReliableOutbox(RecordingFollowUpSender()),
        identity_key=settings.identity_key,
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or load_settings()
    service = build_service(config)
    limiter = RateLimiter(config.rate_limit_per_minute)
    app = FastAPI(
        title="AI Lead Qualification and CRM Agent",
        version="1.0.0",
        docs_url=None if config.is_production else "/docs",
        redoc_url=None,
    )
    app.state.service = service
    app.state.settings = config

    @app.middleware("http")
    async def security_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or secrets.token_hex(12)
        length = request.headers.get("content-length")
        if length:
            try:
                if int(length) > config.max_request_bytes:
                    return Response("request too large", status_code=413)
            except ValueError:
                return Response("invalid content length", status_code=400)
        if request.method in {"POST", "PUT", "PATCH"}:
            body = await request.body()
            if len(body) > config.max_request_bytes:
                return Response("request too large", status_code=413)
        client = request.client.host if request.client else "unknown"
        identity = hash_identifier(client, config.identity_key)
        if not limiter.allow(identity):
            return Response("rate limit exceeded", status_code=429)
        response = await call_next(request)
        response.headers.update(
            {
                "X-Request-ID": request_id,
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "no-referrer",
                "Cache-Control": "no-store",
            }
        )
        return response

    def authorize(provided: str | None) -> None:
        if config.api_key and (provided is None or not hmac.compare_digest(provided, config.api_key)):
            raise HTTPException(status_code=401, detail="invalid API key")

    def decimal_value(value: str | None) -> Decimal | None:
        if value is None:
            return None
        try:
            result = Decimal(value)
        except InvalidOperation as exc:
            raise HTTPException(status_code=422, detail="invalid budget") from exc
        if not result.is_finite():
            raise HTTPException(status_code=422, detail="budget must be finite")
        return result

    def to_lead(payload: LeadInput) -> Lead:
        try:
            return Lead(
                lead_id=payload.lead_id,
                full_name=payload.full_name,
                company=payload.company,
                source=payload.source,
                email=payload.email,
                phone=payload.phone,
                pain_points=tuple(payload.pain_points),
                budget=decimal_value(payload.budget),
                timeline_days=payload.timeline_days,
                requested_demo=payload.requested_demo,
                consent=payload.consent,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    def lead_payload(lead: Lead, duplicate: bool | None = None) -> dict[str, Any]:
        result: dict[str, Any] = {
            "lead_id": lead.lead_id,
            "full_name": lead.full_name,
            "company": lead.company,
            "source": lead.source.value,
            "email": lead.email,
            "phone": lead.phone,
            "pain_points": list(lead.pain_points),
            "budget": str(lead.budget) if lead.budget is not None else None,
            "timeline_days": lead.timeline_days,
            "requested_demo": lead.requested_demo,
            "consent": lead.consent.value,
            "status": lead.status.value,
            "tier": lead.tier.value,
            "score": lead.score,
            "qualification_reasons": list(lead.qualification_reasons),
            "assigned_owner": lead.assigned_owner,
            "follow_up_count": lead.follow_up_count,
            "last_follow_up_at": lead.last_follow_up_at.isoformat() if lead.last_follow_up_at else None,
            "event_count": service.store.event_count(lead.lead_id),
        }
        if duplicate is not None:
            result["duplicate"] = duplicate
        return result

    def handle(action):
        try:
            return action()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="lead not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/health/live")
    def live() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/health/ready")
    def ready() -> dict[str, str]:
        Path(config.database_path).parent.mkdir(parents=True, exist_ok=True)
        return {"status": "ready"}

    @app.post("/leads", status_code=201)
    def intake(payload: LeadInput, x_api_key: str | None = Header(default=None)) -> dict[str, Any]:
        authorize(x_api_key)
        lead, duplicate = handle(lambda: service.intake(to_lead(payload), payload.event_id))
        return lead_payload(lead, duplicate)

    @app.post("/webhooks/leads", status_code=202)
    async def webhook(request: Request, x_signature: str | None = Header(default=None)) -> dict[str, Any]:
        body = await request.body()
        if not verify_signature(body, x_signature, config.webhook_secret):
            raise HTTPException(status_code=401, detail="invalid signature")
        try:
            payload = LeadInput.model_validate_json(body)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail="invalid lead payload") from exc
        lead, duplicate = handle(lambda: service.intake(to_lead(payload), payload.event_id))
        return lead_payload(lead, duplicate)

    @app.get("/leads/{lead_id}")
    def get_lead(lead_id: str, x_api_key: str | None = Header(default=None)) -> dict[str, Any]:
        authorize(x_api_key)
        return lead_payload(handle(lambda: service.get(lead_id)))

    @app.post("/leads/{lead_id}/qualify")
    def qualify(
        lead_id: str, payload: EventInput, x_api_key: str | None = Header(default=None)
    ) -> dict[str, Any]:
        authorize(x_api_key)
        lead, duplicate = handle(lambda: service.requalify(lead_id, payload.event_id))
        return lead_payload(lead, duplicate)

    @app.post("/leads/{lead_id}/consent")
    def consent(
        lead_id: str, payload: EventInput, x_api_key: str | None = Header(default=None)
    ) -> dict[str, Any]:
        authorize(x_api_key)
        lead, duplicate = handle(lambda: service.grant_consent(lead_id, payload.event_id))
        return lead_payload(lead, duplicate)

    @app.post("/leads/{lead_id}/opt-out")
    def opt_out(
        lead_id: str, payload: EventInput, x_api_key: str | None = Header(default=None)
    ) -> dict[str, Any]:
        authorize(x_api_key)
        lead, duplicate = handle(lambda: service.opt_out(lead_id, payload.event_id))
        return lead_payload(lead, duplicate)

    @app.post("/leads/{lead_id}/review")
    def review(
        lead_id: str, payload: ReviewInput, x_api_key: str | None = Header(default=None)
    ) -> dict[str, Any]:
        authorize(x_api_key)
        lead, duplicate = handle(
            lambda: service.human_review(lead_id, payload.event_id, payload.tier, payload.assigned_owner)
        )
        return lead_payload(lead, duplicate)

    @app.post("/follow-ups/run")
    def follow_ups(today: date, x_api_key: str | None = Header(default=None)) -> dict[str, int]:
        authorize(x_api_key)
        summary = service.run_follow_ups(today)
        return {"sent": summary.sent, "escalated": summary.escalated, "skipped": summary.skipped}

    return app
