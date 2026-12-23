# ADR-0002: Guardrail tier and data residency

**Status:** Accepted for synthetic data only, 2026-12-23. **Must be revisited before any real data.**

## Context
Bedrock Guardrails offers tiers. In provider 6.75.0 `aws_bedrock_guardrail` exposes `tier_config` on content and
topic policies and a `cross_region_config` block (guardrail profile). Depending on the tier and profile, the
guardrail may process text in AWS regions outside India. Indian health data would be sensitive personal data
under the DPDP Act 2023, and insurers are also bound by IRDAI rules on data localisation.

## Decision
- `guardrail_tier` is a Terraform variable (`CLASSIC` or `STANDARD`), default `STANDARD` in dev.
- `guardrail_cross_region_profile` is a variable, default empty (no cross-region profile).
- This is acceptable here **only because every record is synthetic** and marked so.
- The local MOCK guardrail adapter implements the same contract (PII tokenising, prompt-attack and denied-topic
  checks) with deterministic rules, so behaviour can be tested without AWS.

## Consequences
- Before real data: pick the tier and region set that keep processing in India, re-run the red-team evals,
  and update this ADR and `docs/threat-model.md`.
- If the stricter tier drops a detector, the local tokeniser (Aadhaar, PAN, policy number) still runs first.
