# AI Lead Qualification and CRM Routing Agent

A security-focused, provider-neutral portfolio project for evidence-based lead scoring, duplicate prevention, CRM routing, consent-aware follow-up and human review.

The repository uses a fictional company and synthetic lead records. It contains no scraped contacts, client leads, CRM credentials, external messages or claims of conversion improvement.

## What it demonstrates

- Lead intake through an authenticated API or signed webhook
- Contact normalization, keyed fingerprints and duplicate-event protection
- Transparent scoring using only submitted budget, timeline, pain points, company, demo request and email-domain evidence
- Hot, warm and cold lead tiers with documented scoring reasons
- Automatic CRM routing for qualified hot and warm leads
- Human review when important evidence is missing or an integration fails
- Explicit consent, opt-out suppression, reminder spacing and follow-up caps
- Durable SQLite state and an auditable lifecycle-event trail
- Bounded CRM and follow-up retries with dead-letter behavior
- API authentication, HMAC webhook validation, rate limits, request-size limits and security headers
- Non-root, read-only Docker packaging and a complete CI quality gate

## Architecture

```mermaid
flowchart TD
    A[Website or signed webhook] --> B[Lead intake service]
    B --> C[Deduplication and audit]
    B --> D[Evidence-based scorer]
    D --> E[CRM routing boundary]
    D --> F[Consent-aware follow-up]
    D --> G[Human review]
```

The included CRM and messaging adapters only record synthetic payloads in memory. Production HubSpot, GoHighLevel, Salesforce, Supabase, email or WhatsApp adapters belong behind the documented integration boundaries.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn main:app --reload
```

Open `http://127.0.0.1:8000/docs` in development.

Create a synthetic lead:

```bash
curl -X POST http://127.0.0.1:8000/leads \
  -H 'Content-Type: application/json' \
  -d '{"event_id":"EVENT-DEMO-1","lead_id":"LEAD-DEMO-1","full_name":"Ada Example","company":"Example Logistics","source":"website","email":"ada@example.com","pain_points":["Manual routing","Slow replies"],"budget":"5000","timeline_days":14,"requested_demo":true,"consent":"granted"}'
```

## Quality checks

The verified local quality gate reports 85 passing tests, 97.72% statement coverage, clean Ruff, Bandit and byte-compilation checks, and no known vulnerabilities in the production dependency set. GitHub Actions also requires a Docker build because the local executor does not provide a Docker daemon.

```bash
ruff check .
ruff format --check .
bandit -q -r lead_agent
python -m pytest -q --cov=lead_agent --cov-report=term-missing --cov-fail-under=90
python -m compileall -q lead_agent main.py tests
pip-audit -r requirements.txt -s osv
docker build -t ai-lead-qualification-crm-agent .
```

## Production boundaries

Before using real lead data:

1. Define a lawful basis, consent language, retention schedule and deletion process.
2. Replace SQLite, local rate limits and in-memory retry queues for multiple replicas.
3. Encrypt contact data and use managed secrets, TLS, roles and field-level access controls.
4. Implement provider-specific CRM idempotency, timeouts, retries and reconciliation.
5. Connect only approved email or WhatsApp providers with suppression and quiet-hour controls.
6. Review scoring rules for discrimination, proxy variables and business-specific evidence.
7. Assign staff ownership and an SLA for review-required leads and dead letters.

See [Scoring](docs/SCORING.md), [Security](SECURITY.md), [Threat model](docs/THREAT_MODEL.md), [Operations](docs/OPERATIONS.md), [Integration boundaries](docs/INTEGRATION.md) and [Validation](docs/VALIDATION.md).
