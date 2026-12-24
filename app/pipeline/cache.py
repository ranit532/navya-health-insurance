"""Stage 2 semantic cache (ADR-0007).

Key partition: tenant | role | product | wording_version | prompt_version | model_id.
A lookup only compares vectors inside one partition, so a hit can never cross tenants or wordings.
Only general policy questions are cached. MOCK: in memory. AWS: ElastiCache Serverless (Valkey)
vector search (adapter added in Phase 5).
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any

from app.pipeline.embeddings import cosine, embed


def cache_key(
    tenant: str, role: str, product: str, wording_version: str, prompt_version: str, model_id: str
) -> str:
    return "|".join([tenant, role, product, wording_version, prompt_version, model_id])


@dataclass
class CacheEntry:
    question: str
    vector: list[float]
    answer: dict[str, Any]
    created: float
    hits: int = 0


@dataclass
class CacheLookup:
    hit: bool
    score: float
    threshold: float
    key: str
    partition_size: int
    answer: dict[str, Any] | None = None
    matched_question: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


class InMemorySemanticCache:
    engine = "in-memory-vectors"

    def __init__(self, threshold: float = 0.95, ttl_s: int = 24 * 3600) -> None:
        self.threshold = threshold
        self.ttl_s = ttl_s
        self._parts: dict[str, list[CacheEntry]] = {}
        self._lock = threading.Lock()

    def lookup(self, key: str, question: str) -> CacheLookup:
        vec = embed(question)
        now = time.time()
        with self._lock:
            entries = [e for e in self._parts.get(key, []) if now - e.created < self.ttl_s]
            self._parts[key] = entries
            best: CacheEntry | None = None
            best_score = 0.0
            for e in entries:
                s = cosine(vec, e.vector)
                if s > best_score:
                    best, best_score = e, s
            if best is not None and best_score >= self.threshold:
                best.hits += 1
                return CacheLookup(
                    True,
                    round(best_score, 4),
                    self.threshold,
                    key,
                    len(entries),
                    best.answer,
                    best.question,
                )
        return CacheLookup(False, round(best_score, 4), self.threshold, key, len(entries))

    def put(self, key: str, question: str, answer: dict[str, Any]) -> None:
        with self._lock:
            self._parts.setdefault(key, []).append(
                CacheEntry(
                    question=question, vector=embed(question), answer=answer, created=time.time()
                )
            )

    def clear_product(self, product: str) -> int:
        """Called by ingestion when a new wording version lands."""
        with self._lock:
            keys = [k for k in self._parts if k.split("|")[2] == product]
            for k in keys:
                del self._parts[k]
        return len(keys)

    def clear(self) -> None:
        with self._lock:
            self._parts.clear()

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {
                "partitions": len(self._parts),
                "entries": sum(len(v) for v in self._parts.values()),
                "hits": sum(e.hits for v in self._parts.values() for e in v),
            }
