# ADR-0005: Ports and adapters, so MOCK runs the same pipeline

**Status:** Accepted, 2026-12-23

## Context
MOCK mode must run on a laptop for $0, but it should exercise the same code path as LIVE so that tests mean something.

## Decision
Each external dependency has an interface and two adapters:

| Port | MOCK adapter | AWS adapter (Phase 3/4) |
|---|---|---|
| Guardrail | rule-based PII/prompt-attack/denied-topic checks | Bedrock `ApplyGuardrail` |
| Token vault | in-memory dict with TTL | DynamoDB + KMS, TTL attribute |
| Semantic cache | in-memory vectors, cosine similarity | ElastiCache Serverless (Valkey) vector search |
| Retriever | local index over the wording chunks, hashed-embedding + keyword scoring | Bedrock Knowledge Base `Retrieve` with metadata filter |
| Model client | deterministic fake model, output prefixed `[MOCK]` | Bedrock Converse with structured output |
| Run store, audit log | in memory | DynamoDB |
| Auth | locally signed short-lived JWT, dev login (MOCK only) | Cognito JWT verified against JWKS |

The orchestrator, gateway, validation, citation check, evaluators, access control and prompts are shared code.

## Consequences
- MOCK proves the plumbing, access control, validation and failure handling, **not** model quality.
  Model quality is measured only by LIVE evals, and MOCK eval numbers are labelled MOCK.
- Dev login is refused at startup unless `RUN_MODE=MOCK` and `ENV != prod`.
