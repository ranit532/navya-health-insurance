"""Run records and stage events (ADR-0003). Every stage appends one event; the UI polls the run.

Only masked text is ever stored in an event. In AWS the store is DynamoDB; in MOCK it is memory.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Literal

StageId = Literal["0a", "0b", "1", "2", "3", "4", "5", "6", "7", "8", "8b"]
StageStatus = Literal["ok", "skipped", "blocked", "failed", "warn"]
RunStatus = Literal["queued", "running", "completed", "blocked", "failed", "needs_human"]
Mode = Literal["MOCK", "DRY_RUN", "LIVE"]

STAGE_NAMES: dict[str, str] = {
    "0a": "Edge and login",
    "0b": "Session and access",
    "1": "Input guardrails",
    "2": "Semantic cache",
    "3": "Retrieval (RAG)",
    "4": "Model gateway",
    "5": "LLM",
    "6": "Observability",
    "7": "Evaluation",
    "8": "Output validation",
    "8b": "Human review",
}

MAX_TEXT = 6000


def clip(text: str | None, n: int = MAX_TEXT) -> str | None:
    if text is None:
        return None
    return text if len(text) <= n else text[:n] + f"... [{len(text) - n} more chars]"


@dataclass
class StageEvent:
    stage: str
    name: str
    status: StageStatus
    started_at: float
    duration_ms: float
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    input_masked: str | None = None
    output_masked: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "name": self.name,
            "status": self.status,
            "started_at": self.started_at,
            "duration_ms": round(self.duration_ms, 2),
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "cost_usd": round(self.cost_usd, 6),
            "input_masked": clip(self.input_masked),
            "output_masked": clip(self.output_masked),
            "details": self.details,
        }


@dataclass
class RunRecord:
    run_id: str
    owner_sub: str
    owner_tenant: str
    kind: Literal["claim_intake", "question"]
    requested_mode: Literal["DRY_RUN", "LIVE"]
    mode: Mode
    backend: Literal["local", "aws"]
    created_at: float
    status: RunStatus = "queued"
    events: list[StageEvent] = field(default_factory=list)
    result: dict[str, Any] | None = None
    trace_id: str | None = None
    scenario: dict[str, Any] | None = None
    input_preview: str = ""

    @property
    def totals(self) -> dict[str, float]:
        return {
            "tokens_in": sum(e.tokens_in for e in self.events),
            "tokens_out": sum(e.tokens_out for e in self.events),
            "cost_usd": round(sum(e.cost_usd for e in self.events), 6),
            "duration_ms": round(sum(e.duration_ms for e in self.events), 2),
        }

    def as_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "kind": self.kind,
            "requested_mode": self.requested_mode,
            "mode": self.mode,
            "backend": self.backend,
            "status": self.status,
            "created_at": self.created_at,
            "events": [e.as_dict() for e in self.events],
            "result": self.result,
            "trace_id": self.trace_id,
            "scenario": self.scenario,
            "totals": self.totals,
            "input_preview": self.input_preview,
        }

    def summary(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "kind": self.kind,
            "mode": self.mode,
            "status": self.status,
            "created_at": self.created_at,
            "input_preview": self.input_preview,
            "totals": self.totals,
            "scenario": (self.scenario or {}).get("id"),
        }


class RunStore:
    def __init__(self, max_runs: int = 2000) -> None:
        self._runs: dict[str, RunRecord] = {}
        self._lock = threading.Lock()
        self._max = max_runs

    def create(self, **kw: Any) -> RunRecord:
        rec = RunRecord(run_id="run_" + uuid.uuid4().hex[:16], created_at=time.time(), **kw)
        with self._lock:
            if len(self._runs) >= self._max:
                oldest = min(self._runs.values(), key=lambda r: r.created_at)
                del self._runs[oldest.run_id]
            self._runs[rec.run_id] = rec
        return rec

    def get(self, run_id: str) -> RunRecord | None:
        with self._lock:
            return self._runs.get(run_id)

    def all(self) -> list[RunRecord]:
        with self._lock:
            return sorted(self._runs.values(), key=lambda r: r.created_at, reverse=True)

    def append(self, run: RunRecord, event: StageEvent) -> None:
        with self._lock:
            run.events.append(event)
