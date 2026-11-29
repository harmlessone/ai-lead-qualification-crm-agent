# Security Policy

## Reporting

Do not open public issues containing lead data, credentials, private webhook samples or exploitable details. Contact the repository owner privately with reproduction steps, impact and the affected commit.

## Included controls

- HMAC-SHA256 verification over raw webhook bodies
- Constant-time API-key comparison
- Production startup failure for missing or weak secrets
- Keyed contact fingerprints and duplicate-event claims
- Explicit consent and opt-out suppression
- Evidence-based scoring with human review for incomplete records
- Request-size and rate limits
- Bounded retries and dead-letter records
- Non-root, read-only container deployment
- Dependency audit in CI

## Operator responsibilities

This example is not a hosted CRM or marketing platform. Operators must provide TLS, encryption, role-based access, secret rotation, provider reconciliation, monitoring, backups, deletion workflows, retention enforcement, incident response and applicable privacy and marketing-law controls.
