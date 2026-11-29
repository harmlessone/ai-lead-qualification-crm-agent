# Operations Guide

## Health and monitoring

- `GET /health/live` confirms process responsiveness.
- `GET /health/ready` confirms the local data directory can be prepared.
- Monitor signature failures, duplicate rates, review queue age, routing failures, follow-up volume, opt-outs, dead letters, database capacity and backup freshness.

Never log API keys, webhook secrets, complete contact data or follow-up bodies.

## Scheduler

Call `POST /follow-ups/run?today=YYYY-MM-DD` from an authenticated scheduler. A production system should use a durable job platform, distributed lock and one run identifier per schedule.

## Recovery

Use SQLite-aware snapshots and test restoration. For multiple replicas, move lead state, rate limits, event claims and retry queues to shared managed services.

## Incident response

1. Stop intake or follow-up jobs.
2. Disable affected source, CRM or messaging adapters.
3. Rotate compromised credentials.
4. Preserve audit evidence without exposing contact data.
5. Reconcile CRM records, suppression state and event identifiers.
6. Resume only after access, idempotency and consent controls are verified.
