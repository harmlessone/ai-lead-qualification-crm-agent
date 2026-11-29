# Integration Boundaries

## CRM providers

`CRMAdapter` is the outbound CRM port. A production HubSpot, GoHighLevel, Salesforce or Supabase adapter must use provider-side idempotency, field mapping, timeouts, retry classification, access controls and reconciliation. Only the minimum required lead fields should be transferred.

## Messaging providers

`FollowUpSender` is the messaging port. An email or WhatsApp implementation must enforce consent, templates, quiet hours, unsubscribe rules, suppression lists, timeouts and durable dead-letter handling.

## Lead sources

The generic webhook verifies HMAC over the raw body. A real source adapter must implement that provider's exact signing scheme, timestamps, replay window and event identifiers.

## AI providers

No external AI model is required. If an AI classifier is added, it must use structured output, constrained evidence fields, confidence thresholds, prompt-injection defenses and mandatory human review. It must not invent qualification evidence or contact leads directly.
