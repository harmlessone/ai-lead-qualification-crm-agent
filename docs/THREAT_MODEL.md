# Threat Model

| Risk | Included control | Remaining deployment work |
|---|---|---|
| Forged lead event | HMAC validation over raw body | Provider signing rules and replay window |
| Duplicate intake or routing | Event claims and keyed contact fingerprint | Provider reconciliation and shared idempotency store |
| Contact-data leakage | Synthetic fixtures and no body logging | Encryption, roles, retention and deletion workflows |
| Unwanted follow-up | Explicit consent and opt-out suppression | Jurisdiction-specific consent and suppression service |
| Excessive contact | Follow-up spacing and maximum count | Quiet hours, channel limits and campaign governance |
| Biased or unsupported qualification | Transparent rules and human review | Fairness review and approved business criteria |
| CRM or messaging outage | Bounded retry and dead-letter handling | Durable queues, alerting and replay tools |
| Prompt injection | No model or tool execution in scoring | Constrain future AI inputs and tool access |
| Secret compromise | Production secret requirements | Managed secrets, rotation and incident response |

The reference implementation never purchases data, enriches personal profiles, contacts real people, predicts protected traits or claims a lead will convert.
