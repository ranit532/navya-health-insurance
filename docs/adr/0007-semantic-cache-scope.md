# ADR-0007: Semantic cache scope

**Status:** Accepted, 2026-12-23

## Context
A semantic cache saves tokens but can leak one user's answer to another, or serve an answer based on outdated wording.

## Decision
- Cache key partition: `tenant | role | product | wording_version | prompt_version | model_id`. A lookup only
  compares vectors inside one partition, so a hit can never cross tenants, roles or wording versions.
- Only `general_question` runs are cacheable. Claim intake, anything with a claim/policy/customer ID, any
  input where the tokeniser replaced something, and any input flagged by the guardrail are never cached.
- Similarity threshold starts at 0.95 (cosine). Hits and scores are shown in the Stage 2 trace event.
- Ingesting a new wording version clears the affected product partition (only if the cache exists).

## Consequences
- Lower hit rate than a global cache. This is intended.
- Phase 5 adds a test that proves there are no cross-tenant hits.
