"""Stage 6 observability: OpenTelemetry spans for every stage.

MOCK keeps spans in memory so the UI can show them (and optionally prints them to the console).
AWS exports OTLP to the ADOT collector sidecar, which forwards to X-Ray and CloudWatch (Phase 4).
Spans carry stage numbers, durations, tokens and costs, never raw text.
"""

from __future__ import annotations

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    ConsoleSpanExporter,
    SimpleSpanProcessor,
)
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

_memory = InMemorySpanExporter()
_configured = False


def setup(exporter: str, service: str = "claim-copilot-api") -> None:
    global _configured
    if _configured:
        return
    provider = TracerProvider(resource=Resource.create({"service.name": service}))
    provider.add_span_processor(SimpleSpanProcessor(_memory))
    if exporter == "console":
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    elif exporter == "otlp":  # pragma: no cover - needs a collector
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    _configured = True


def tracer() -> trace.Tracer:
    return trace.get_tracer("claim-copilot")


def spans_for_trace(trace_id_hex: str) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for s in _memory.get_finished_spans():
        if format(s.context.trace_id, "032x") != trace_id_hex:
            continue
        out.append(
            {
                "name": s.name,
                "span_id": format(s.context.span_id, "016x"),
                "parent": format(s.parent.span_id, "016x") if s.parent else None,
                "duration_ms": round(((s.end_time or 0) - (s.start_time or 0)) / 1e6, 2),
                "attributes": dict(s.attributes or {}),
            }
        )
    return out


def clear_memory() -> None:
    _memory.clear()
