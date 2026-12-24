# ADR-0004: In-house model gateway (no LiteLLM)

**Status:** Accepted, 2026-12-23

## Context
Calls to Bedrock need timeouts, retries, failover between models, cost control and an emergency stop.
Generic proxies add a large dependency surface and their own config language, and hide behaviour that this
project wants to show stage by stage in the trace.

## Decision
A small Python module (`app/pipeline/gateway.py`) with:
- per-call timeout, one retry layer (exponential backoff with full jitter, retry only on throttling/timeouts/5xx),
- a circuit breaker per model (opens after N consecutive failures, half-opens after a cool-down),
- a fallback chain per task (primary, then challenger, then cheap),
- a per-tenant daily token budget and a global kill switch, both checked **before** every model call,
- pricing table per model to estimate cost per call.
Models are called through a `ModelClient` interface: `MockModelClient` (MOCK) and `BedrockModelClient` (Converse API).

## Consequences
- Every retry, breaker state change and fallback is visible in the Stage 4 trace event.
- We own the code and its tests (`tests/app/test_gateway.py`).
- Only one retry layer: the boto3 client is configured with `max_attempts = 1` so retries do not multiply.
