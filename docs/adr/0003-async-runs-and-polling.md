# ADR-0003: Async runs with polling

**Status:** Accepted, 2026-12-23

## Context
API Gateway HTTP APIs have a 30-second integration timeout. A claim run (guardrails, retrieval, LLM, validation,
maybe one repair) can take longer. The UI must also show each stage as it happens.

## Decision
- `POST /runs` validates the request, stores a run in state `queued`, starts it in the background and returns
  `{run_id, mode}` with HTTP 202.
- Every stage appends an event: stage number, status, start, duration, tokens, cost, masked input and output,
  stage-specific details (cache score, chunks, guardrail verdict, retries, validation errors).
- `GET /runs/{id}` returns events and result. The UI polls about every 700 ms until the run is terminal.
- Access to a run is checked on every read: owner, same-tenant adjuster, or admin.

## Consequences
- Simple, works on HTTP API without WebSockets. Polling cost is negligible at demo scale.
- In MOCK the run store is in memory; in AWS it is DynamoDB (runs and events tables, on-demand).
- Server-sent events or WebSockets can replace polling later without changing the event model.
