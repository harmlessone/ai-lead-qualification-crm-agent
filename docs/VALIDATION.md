# Validation Evidence

The automated suite checks:

- lead identifiers, contacts, money, timeline and timestamp validation
- production secret requirements
- transparent score thresholds, reasons and missing-evidence review
- duplicate events and duplicate contacts
- SQLite state, event history and contact fingerprints
- successful and failed CRM routing
- explicit consent, opt-out suppression and human review
- follow-up eligibility, spacing, caps, failures and escalation
- API authentication, validation, security headers, rate and body-size limits
- signed webhook acceptance and forged or malformed webhook rejection

CI also runs formatting, linting, Bandit static security analysis, byte-compilation, production dependency auditing and a Docker build.

## Current verified result

- 85 automated tests passed
- 97.72% statement coverage
- Ruff lint and formatting checks passed
- Bandit static security analysis passed
- Python byte-compilation passed
- the production dependency audit reported no known vulnerabilities

The Docker build is defined as a required GitHub Actions step. It is not claimed as locally verified because the local executor does not provide a Docker daemon.

## Evidence limits

Tests use synthetic leads and a fictional company. They do not establish live CRM synchronization, legal compliance, message delivery, improved conversion, reduced response time, generated revenue or customer acceptance. Those claims require evidence from an authorized deployment.
